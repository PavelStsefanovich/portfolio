# Portfolio Website (`pavel.stsefanovich.com`)

Personal engineering website for **Pavel Stsefanovich** (*Cloud, DevSecOps & AI Platform Engineer*), built with a snappy **Interactive Bento Hub** frontend and a tiny, zero-maintenance serverless backend on AWS.

> **Documentation:**
> - System Architecture & Contracts: [docs/architecture.md](docs/architecture.md)
> - Project Plan & Milestone Tracker: [docs/roadmap.md](docs/roadmap.md)
> - Agent & Contributor Guidelines: [AGENTS.md](AGENTS.md)

---

## Overview

- **Frontend (`frontend/`):** Lightweight React 18 + TypeScript + Vite + CSS Custom Properties + `lucide-react` icons featuring a Pure Option A Interactive Bento Hub layout, Dark/Light zero-flash theming, curated GitHub repository cards, a privacy-safe Contact Modal, DRY S3-backed **Field Notes** with YouTube/OpenGraph thumbnail previews and `IntersectionObserver` infinite scroll, and a protected `/owner` (`/admin`) Cognito PKCE sign-in route.
- **Backend API (`backend/`):** Minimal Python 3.13 (`uv`) FastAPI + Mangum AWS Lambda (`arm64`) serving:
  - Public **Contact API** (`POST /api/contact`) delivered via **Amazon SES** (`Reply-To` sender), protected by API Gateway throttling, hidden honeypot, minimum fill-time, and a stateless **self-hosted SHA-256 Proof-of-Work** challenge (zero third-party scripts or external CAPTCHA accounts, \$0/mo).
  - Owner-authenticated **Field Notes API** (`PyJWT` JWKS + SSRF-safe link/thumbnail fetcher) publishing edge-cached static JSON pages (`/feed/*`) and thumbnails (`/thumbs/*`) to S3/CloudFront with zero database tables.
- **Application Infra (`infra/`, Phase 4):** Pulumi (Python 3.13 + `uv`) consuming shared Route 53, wildcard ACM, KMS, and Pulumi state contracts from `cloud-foundation` via AWS SSM Parameter Store—provisioning CloudFront OAC, private S3 web & content buckets, Cognito single-owner User Pool, JS 2.0 edge functions, throttled HTTP API Gateway v2, ARM64 Lambda, and SES Route 53 DKIM records with zero VPC/NAT costs.

---

## Repository Layout

```text
portfolio/
├── frontend/          # React + TypeScript + Vite Interactive Bento Hub UI
├── backend/           # Python 3.13 ARM64 Lambda (Contact PoW + Field Notes API)
├── infra/             # Pulumi (Python 3.13) AWS infrastructure components (Phase 4)
├── docs/              # Architecture specs & milestone roadmap
├── .github/workflows/ # CI checks & passwordless AWS OIDC deployment (Phase 4)
├── AGENTS.md          # Architectural invariants & agent workflow rules
└── Makefile           # Unified local dev, lint, test, and build targets
```

---

## Quick Start (Local Development)

1. **Install dependencies:**
   ```bash
   make sync
   ```
2. **Seed sample local Field Notes (optional, stored strictly in gitignored `.local-data/`):**
   ```bash
   make seed-notes
   ```
3. **Run backend (`:8000`) and frontend (`:5173`) together:**
   ```bash
   make dev
   ```
   - Open `http://localhost:5173` to preview the site and test the Contact Modal (submissions log to `.local-data/contact-messages.jsonl`).
   - Open `http://localhost:5173/owner` (or `/admin`) to test Local Dev Owner sign-in and Field Notes publishing/editing/deleting.
4. **Lint, test, and build:**
   ```bash
   make lint
   make test
   make build
   make build-lambda
   ```
