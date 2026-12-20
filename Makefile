.PHONY: help sync dev stop-dev dev-backend dev-frontend \
	seed-notes seed-notes-prod export-notes import-notes sync-notes-to-prod sync-notes-from-prod \
	build-lambda lint test build infra-login preview deploy-infra deploy-frontend deploy destroy

ENV ?= prod
TARGET ?= prod
FILE ?= .local-data/backups/field-notes.json
MODE ?= merge
YES ?= 0

help:
	@echo "Setup & Quality:"
	@echo "  make sync                          Install backend, infra, and frontend dependencies"
	@echo "  make lint                          Run Ruff (backend + infra) and TypeScript typecheck"
	@echo "  make test                          Run backend, infra, and frontend test suites"
	@echo "  make build                         Build production frontend Vite bundle"
	@echo "  make build-lambda                  Build Python 3.13 ARM64 Lambda bundle in backend/.lambda-build/"
	@echo ""
	@echo "Local Development:"
	@echo "  make dev                           Run FastAPI backend (:8000) and Vite frontend (:5173) together"
	@echo "  make stop-dev                      Stop leftover local FastAPI/Vite workspace dev processes"
	@echo "  make dev-backend                   Run FastAPI backend locally with hot reload on :8000"
	@echo "  make dev-frontend                  Run Vite frontend dev server on :5173"
	@echo ""
	@echo "Field Notes (Import / Export / Sync):"
	@echo "  make seed-notes                    Seed sample Field Notes into local dev (.local-data/content/)"
	@echo "  make seed-notes-prod               Seed sample Field Notes into AWS prod S3 (deduped)"
	@echo "  make export-notes                  Export Field Notes (TARGET=prod|local FILE=...)"
	@echo "  make import-notes                  Import Field Notes JSON (TARGET=prod|local FILE=... MODE=merge|replace)"
	@echo "  make sync-notes-to-prod            Push local .local-data/content/ notes -> prod S3 (MODE=merge|replace)"
	@echo "  make sync-notes-from-prod          Pull prod S3 notes + thumbs -> local .local-data/content/ (MODE=merge|replace)"
	@echo ""
	@echo "AWS Deploy & Teardown (ENV=prod):"
	@echo "  make infra-login                   Log into S3 Pulumi backend and select stack $(ENV)"
	@echo "  make preview                       Build Lambda + run Pulumi preview for $(ENV)"
	@echo "  make deploy-infra                  Build Lambda + run Pulumi up for $(ENV) (YES=1 skips prompt)"
	@echo "  make deploy-frontend               Build Vite with Pulumi Cognito outputs, sync to S3, invalidate CloudFront"
	@echo "  make deploy                        Full pipeline: lint -> test -> deploy-infra -> deploy-frontend"
	@echo "  make destroy                       Safely tear down all $(ENV) AWS resources (zero leftover cost)"

sync:
	cd backend && env -u VIRTUAL_ENV uv sync
	cd infra && env -u VIRTUAL_ENV uv sync
	cd frontend && npm install

stop-dev:
	@bash -c ' \
		pkill -TERM -f "$(CURDIR)/[b]ackend/.venv" 2>/dev/null || true; \
		pkill -TERM -f "$(CURDIR)/[f]rontend/node_modules" 2>/dev/null || true; \
		sleep 0.5; \
		pkill -KILL -f "$(CURDIR)/[b]ackend/.venv" 2>/dev/null || true; \
		pkill -KILL -f "$(CURDIR)/[f]rontend/node_modules" 2>/dev/null || true; \
		if command -v lsof >/dev/null 2>&1 && lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then \
			echo "Port 8000 is still held by another process:" >&2; \
			lsof -nP -iTCP:8000 -sTCP:LISTEN >&2; \
			exit 1; \
		fi; \
		echo "Stopped local workspace dev servers." \
	'

dev:
	@bash -c ' \
		set +m; \
		PYTHON_BIN="backend/.venv/bin/python"; \
		if [ ! -x "$$PYTHON_BIN" ]; then PYTHON_BIN="python3"; fi; \
		if "$$PYTHON_BIN" -c "import socket, sys; \
			sys.exit(0 if any((lambda s: (s.settimeout(0.3), rc := s.connect_ex((h, 8000)), s.close())[1] == 0)(socket.socket(f, socket.SOCK_STREAM)) for f, h in ((socket.AF_INET, \"127.0.0.1\"), (socket.AF_INET6, \"::1\"))) else 1)" 2>/dev/null; then \
			echo "Error: port 8000 is already in use." >&2; \
			if command -v lsof >/dev/null 2>&1; then lsof -nP -iTCP:8000 -sTCP:LISTEN >&2 || true; fi; \
			echo "Run \"make stop-dev\" (or stop the process holding port 8000) and retry." >&2; \
			exit 1; \
		fi; \
		BACKEND_PID=""; FRONTEND_PID=""; \
		cleanup() { \
			trap - INT TERM EXIT; \
			for pid in "$$FRONTEND_PID" "$$BACKEND_PID"; do \
				if [ -n "$$pid" ]; then kill -TERM -"$$pid" 2>/dev/null || true; fi; \
			done; \
			sleep 0.4; \
			for pid in "$$FRONTEND_PID" "$$BACKEND_PID"; do \
				if [ -n "$$pid" ]; then kill -KILL -"$$pid" 2>/dev/null || true; fi; \
			done; \
			wait 2>/dev/null || true; \
		}; \
		trap cleanup INT TERM EXIT; \
		setsid bash -c "cd backend && exec env -u VIRTUAL_ENV uv run uvicorn portfolio_api.api.main:app --reload --reload-dir src --port 8000" & \
		BACKEND_PID=$$!; \
		READY=0; \
		for _ in $$(seq 1 60); do \
			if ! kill -0 "$$BACKEND_PID" 2>/dev/null; then \
				echo "Backend exited unexpectedly." >&2; \
				exit 1; \
			fi; \
			if "$$PYTHON_BIN" -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/api/health\", timeout=1)" >/dev/null 2>&1; then \
				READY=1; \
				break; \
			fi; \
			sleep 0.25; \
		done; \
		if [ "$$READY" -ne 1 ]; then \
			echo "Timed out waiting for FastAPI backend on :8000." >&2; \
			exit 1; \
		fi; \
		setsid bash -c "cd frontend && exec npm run dev" & \
		FRONTEND_PID=$$!; \
		wait -n "$$BACKEND_PID" "$$FRONTEND_PID" 2>/dev/null || wait \
	'

dev-backend:
	cd backend && env -u VIRTUAL_ENV uv run uvicorn portfolio_api.api.main:app --reload --reload-dir src --port 8000

dev-frontend:
	cd frontend && npm run dev

seed-notes:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py seed --target local --mode "$(MODE)"

seed-notes-prod:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py seed --target prod --env "$(ENV)" --mode "$(MODE)"

export-notes:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py export --target "$(TARGET)" --env "$(ENV)" --file "$(FILE)"

import-notes:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py import --target "$(TARGET)" --env "$(ENV)" --file "$(FILE)" --mode "$(MODE)"

sync-notes-to-prod:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py sync --direction to-prod --env "$(ENV)" --mode "$(MODE)"

sync-notes-from-prod:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/notes_io.py sync --direction from-prod --env "$(ENV)" --mode "$(MODE)"

build-lambda:
	cd backend && env -u VIRTUAL_ENV uv run python scripts/build_lambda.py

lint:
	cd backend && env -u VIRTUAL_ENV uv run ruff check .
	cd infra && env -u VIRTUAL_ENV uv run ruff check .
	cd frontend && npm run typecheck

test:
	cd backend && env -u VIRTUAL_ENV uv run pytest -v
	cd infra && env -u VIRTUAL_ENV uv run pytest -v
	cd frontend && npm test

build:
	cd frontend && npm run build

infra-login:
	./infra/scripts/pulumi_login.sh "$(ENV)"

preview: build-lambda
	./infra/scripts/pulumi_login.sh "$(ENV)"
	cd infra && env -u VIRTUAL_ENV uv run pulumi preview

deploy-infra: build-lambda
	./infra/scripts/pulumi_login.sh "$(ENV)"
	@if [ "$(YES)" = "1" ]; then \
		cd infra && env -u VIRTUAL_ENV uv run pulumi up --yes --non-interactive; \
	else \
		cd infra && env -u VIRTUAL_ENV uv run pulumi up; \
	fi

deploy-frontend:
	./infra/scripts/deploy_frontend.sh "$(ENV)"

deploy: lint test deploy-infra deploy-frontend

destroy:
	./infra/scripts/destroy.sh "$(ENV)"
