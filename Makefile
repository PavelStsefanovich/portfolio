.PHONY: help sync dev stop-dev dev-backend dev-frontend seed-notes build-lambda lint test build

help:
	@echo "Available targets:"
	@echo "  make sync          Install backend and frontend dependencies"
	@echo "  make dev           Run FastAPI backend (:8000) and Vite frontend (:5173) together"
	@echo "  make stop-dev      Stop leftover local FastAPI/Vite workspace dev processes"
	@echo "  make dev-backend   Run FastAPI backend locally with hot reload on :8000"
	@echo "  make dev-frontend  Run Vite frontend dev server on :5173"
	@echo "  make seed-notes    Seed local gitignored Field Notes (.local-data/content/)"
	@echo "  make build-lambda  Build Python 3.13 ARM64 Lambda bundle in backend/.lambda-build/"
	@echo "  make lint          Run Ruff (backend) and TypeScript typecheck (frontend)"
	@echo "  make test          Run backend pytest suite and frontend Vitest suite"
	@echo "  make build         Build production frontend Vite bundle"

sync:
	cd backend && uv sync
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
		setsid bash -c "cd backend && exec uv run uvicorn portfolio_api.api.main:app --reload --reload-dir src --port 8000" & \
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
	cd backend && uv run uvicorn portfolio_api.api.main:app --reload --reload-dir src --port 8000

dev-frontend:
	cd frontend && npm run dev

seed-notes:
	cd backend && uv run python scripts/seed_dev_notes.py

build-lambda:
	cd backend && uv run python scripts/build_lambda.py

lint:
	cd backend && uv run ruff check .
	cd frontend && npm run typecheck

test:
	cd backend && uv run pytest -v
	cd frontend && npm test

build:
	cd frontend && npm run build
