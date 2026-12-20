# Portfolio Project Roadmap & Milestone Tracker

> **For Humans & Agents:** Update this file whenever a task or milestone is completed and verified. Checkboxes (`[x]`) indicate verified deliverables.

## Current Status
- **Active Phase:** Phase 5 Complete & Live at `https://pavel.stsefanovich.com` — Hardened App-CD OIDC CI/CD & Operations Verified
- **Design Direction:** Direction 3 — Pure Option A Interactive Bento Hub (`React 18 + TypeScript + Vite + CSS Variables`) + DRY S3-Backed Field Notes (`/owner` PKCE) + Tiny Serverless Contact API (`ARM64 Python 3.13 Lambda + Amazon SES + Stateless SHA-256 Proof-of-Work`)
- **Domain:** `pavel.stsefanovich.com`

---

## Phase 1: Minimal Public-Safe Git Bootstrap (`portfolio`)
- [x] Initialize `git` repository on `main` branch (`/home/pavel/workshop/portfolio`)
- [x] Expand `.gitignore` to exclude `_ref/`, Python/`uv` caches, Node/`dist`, `.env*`, and editor files
- [x] Create public-safe `README.md`, `AGENTS.md`, `docs/architecture.md`, and `docs/roadmap.md` with zero PII, secrets, or hardcoded AWS Account IDs

---

## Phase 2: `cloud-foundation` Sanitization & GitHub OIDC Role
- [x] Created `sanitize-and-portfolio-oidc` branch in `cloud-foundation`, externalized `AWS_ACCOUNT_ID` and `BILLING_ALERT_EMAIL` via `get_env()` (`.env.example`), and scrubbed hardcoded account IDs from docs (merged & history-rewritten to `main`)
- [x] Added least-privilege `portfolio` GitHub OIDC deploy role (`global-us-east-1-iam-portfolio-deploy`) to `cloud-foundation/live/aws/workloads/_global/github-oidc/terragrunt.hcl`
- [x] Add `cognito-idp:*` permission to the `portfolio` OIDC role in `cloud-foundation/live/aws/workloads/_global/github-oidc/terragrunt.hcl`, verify zero infrastructure drift (`terragrunt run --all plan`), and apply `_global/github-oidc` from workstation before Phase 4 deploy

---

## Phase 3: Frontend Bento Hub (`frontend/`) & Contact / Field Notes API (`backend/`)
- [x] Create root `Makefile` (`sync`, `dev`, `stop-dev`, `seed-notes`, `build-lambda`, `lint`, `test`, `build`) and `.env.example`
- [x] Implement `backend/` (Python 3.13 + `uv`): config, stateless HMAC SHA-256 Proof-of-Work, honeypot + timing + Pydantic validation, Amazon SES mailer, Cognito OIDC JWKS owner guard (`PyJWT`), SSRF-safe URL/YouTube preview fetcher, S3/local Field Notes chunk publisher, and `pytest` unit suite
- [x] Implement `frontend/` (React 18 + TS + Vite + CSS Variables + `lucide-react`): Pure Option A Interactive Bento Hub (Hero + Craft, full-width Architecture Strip, 4 GitHub repo cards), Dark/Light theme switcher, DRY S3-backed Field Notes with thumbnails & `IntersectionObserver` infinite scroll, dedicated protected `/owner` (`/admin`) PKCE login & Note composer (`Sign out` in `BentoHeader`), Contact Modal with Web Worker PoW, and `vitest` unit suite

---

## Phase 4: Pulumi Infrastructure (`infra/`) & CI/CD (`.github/workflows/`)
- [x] Add `cognito-idp:*` (and `CloudWatchLogsDelivery`) permission to the `portfolio` deploy role in `cloud-foundation/live/aws/workloads/_global/github-oidc/terragrunt.hcl`
- [x] Implement `infra/` (`Pulumi.yaml`, `Pulumi.prod.yaml`, `pyproject.toml`, `config.py`, `components/{storage,auth,email,api,cdn}.py`, `__main__.py`, `tests/test_infra.py`):
  - Private S3 `web-assets` & `content` buckets (OAC)
  - Cognito single-owner User Pool (`allow_admin_create_user_only=True`) + Hosted UI domain + PKCE client
  - SES Domain Identity (`stsefanovich.com`) + Route 53 DKIM records
  - Throttled HTTP API Gateway v2 (`2 req/s`, burst `5`) + Python 3.13 ARM64 Lambda + explicit 7-day CloudWatch Log Groups + least-privilege IAM (cycle-free SSM `distribution_id` lookup + `cdn.py`-attached `cloudfront:CreateInvalidation` policy)
  - CloudFront CDN with JS 2.0 `viewer-request` SPA rewrite, `/feed/*` guard blocking `/feed/items.json`, `/thumbs/*` caching, AWS-managed `SecurityHeadersPolicy`, and `pavel.stsefanovich.com` Route 53 `A`/`AAAA` Alias
- [x] Add `.github/workflows/ci.yml` and `.github/workflows/deploy.yml` using passwordless AWS OIDC (setting `VITE_API_BASE_URL`, `VITE_COGNITO_DOMAIN`, `VITE_COGNITO_CLIENT_ID` at frontend build)

---

## Phase 5: First Production Deploy (`pavel.stsefanovich.com`) & Smoke Test
- [x] Build `backend/.lambda-build/` (`make build-lambda`), initialize Pulumi `prod` stack with KMS secrets (`contactRecipientEmail`, `ownerEmail`, `powHmacSecret`), run `pulumi preview` and `pulumi up`
- [x] Build `frontend/dist/` with `VITE_API_BASE_URL=/api`, `VITE_COGNITO_DOMAIN`, `VITE_COGNITO_CLIENT_ID`, sync to S3 with immutable asset cache headers, and invalidate CloudFront `/*`
- [x] Provision single owner user in Cognito (`aws cognito-idp admin-create-user`), verify recipient email in Amazon SES Sandbox, and smoke-test `https://pavel.stsefanovich.com` (Bento UI, Dark/Light mode, `/api/health`, Contact Modal PoW → Gmail delivery with `Reply-To`, `/owner` Cognito PKCE sign-in → publish/edit/delete Field Note, `/feed/items.json` blocked at `404`, and 7-day CloudWatch Log Groups)

---

## Post-Launch Hardening & Operations
- [x] Unified `Makefile` operational targets (`preview`, `deploy-infra`, `deploy-frontend`, `deploy`, `destroy`, Field Notes targets) with `env -u VIRTUAL_ENV` and lifecycle scripts under `infra/scripts/`
- [x] Portable Field Notes export/import/seed/sync CLI (`backend/scripts/notes_io.py`) with `pytest` coverage (`backend/tests/test_notes_io.py`) and complete runbook (`docs/operations.md`)
- [x] Hardened App-CD-only GitHub OIDC split: `ci.yml` auto-runs on PRs & pushes to `main`; `deploy.yml` runs strictly on manual `workflow_dispatch` with `id-token: write` scoped to `jobs.deploy`, `StringEquals` immutable OIDC subject, Python `3.13`, and 40-char `node24` commit SHA-pinned Actions (no Pulumi/IAM/KMS/state access in CI/CD) — verified with live production deploy
