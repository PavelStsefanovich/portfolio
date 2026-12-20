# Portfolio Website (`pavel.stsefanovich.com`)

Personal engineering website for **Pavel Stsefanovich** (*Cloud, DevSecOps & AI Platform Engineer*), built with a snappy **Interactive Bento Hub** frontend and a tiny, zero-maintenance serverless backend on AWS.

> **Documentation:**
> - Operations Runbook (Deploy, Sync Notes, App-CD OIDC, Destroy): [docs/operations.md](docs/operations.md)
> - System Architecture & Contracts: [docs/architecture.md](docs/architecture.md)
> - Project Plan & Milestone Tracker: [docs/roadmap.md](docs/roadmap.md)
> - Agent & Contributor Guidelines: [AGENTS.md](AGENTS.md)

---

## Overview

- **Frontend (`frontend/`):** Lightweight React 18 + TypeScript + Vite + CSS Custom Properties + `lucide-react` icons featuring a Pure Option A Interactive Bento Hub layout, Dark/Light zero-flash theming, curated GitHub repository cards, a privacy-safe Contact Modal, DRY S3-backed **Field Notes** with YouTube/OpenGraph thumbnail previews and `IntersectionObserver` infinite scroll, and a protected `/owner` (`/admin`) Cognito PKCE sign-in route.
- **Backend API (`backend/`):** Minimal Python 3.13 (`uv`) FastAPI + Mangum AWS Lambda (`arm64`) serving:
  - Public **Contact API** (`POST /api/contact`) delivered via **Amazon SES** (`Reply-To` sender), protected by API Gateway throttling, hidden honeypot, minimum fill-time, and a stateless **self-hosted SHA-256 Proof-of-Work** challenge (zero third-party scripts or external CAPTCHA accounts, \$0/mo).
  - Owner-authenticated **Field Notes API** (`PyJWT` JWKS + SSRF-safe link/thumbnail fetcher) publishing edge-cached static JSON pages (`/feed/*`) and thumbnails (`/thumbs/*`) to S3/CloudFront with zero database tables.
- **Application Infra (`infra/`):** Pulumi (Python 3.13 + `uv`) consuming shared Route 53, wildcard ACM, KMS, and Pulumi state contracts from `cloud-foundation` via AWS SSM Parameter Store—provisioning CloudFront OAC, private S3 web & content buckets, Cognito single-owner User Pool, JS 2.0 edge functions, throttled HTTP API Gateway v2, ARM64 Lambda, and SES Route 53 DKIM records with zero VPC/NAT costs. Infrastructure changes run manually from the workstation (`make deploy-infra` / `make destroy`), while GitHub Actions `deploy.yml` uses a hardened App-CD-only OIDC role (`workflow_dispatch` gate) restricted to Lambda code updates, `web-assets` S3 sync, and ABAC-scoped CloudFront invalidations.

---

## Repository Layout

```text
portfolio/
├── frontend/          # React + TypeScript + Vite Interactive Bento Hub UI
├── backend/           # Python 3.13 ARM64 Lambda (Contact PoW + Field Notes API)
├── infra/             # Pulumi (Python 3.13) AWS infrastructure & lifecycle scripts
├── docs/              # Architecture specs, operations runbook & roadmap
├── .github/workflows/ # Auto CI checks & manual-gate deploy (AWS OIDC)
├── AGENTS.md          # Architectural invariants & agent workflow rules
└── Makefile           # Unified dev, Field Notes sync, lint, test, deploy & destroy
```

---

## Quick Start & Common Commands

Run `make help` for the full list, or see [docs/operations.md](docs/operations.md) for the complete zero-to-production and teardown guide.

| Category | Command | Purpose |
| :--- | :--- | :--- |
| **Setup & QA** | `make sync` | Install `backend/`, `infra/`, and `frontend/` dependencies |
| | `make lint` / `make test` | Run Ruff (`backend` + `infra`), `tsc`, `pytest`, and `vitest` |
| | `make build` / `make build-lambda` | Build Vite production bundle and ARM64 Lambda package |
| **Local Dev** | `make dev` | Run FastAPI (`:8000`) and Vite (`:5173`) together |
| | `make stop-dev` | Stop any leftover local dev processes |
| **Field Notes** | `make seed-notes` / `make seed-notes-prod` | Seed 8 sample notes into local dev or AWS prod S3 (deduped) |
| | `make export-notes` / `make import-notes FILE=...` | Export or import portable Field Notes JSON (`TARGET=prod\|local`) |
| | `make sync-notes-to-prod` / `make sync-notes-from-prod` | Sync notes & thumbnails between local dev and AWS prod |
| **AWS Ops** | `make preview` / `make deploy` | Preview or run full pipeline (`lint` → `test` → `deploy-infra` → `deploy-frontend`) |
| | `make deploy-frontend` / `make deploy-infra` | Deploy frontend-only or infra/Lambda-only updates |
| | `make destroy` | Safely empty buckets, lift protection, and destroy all AWS resources (\$0 leftover cost) |
