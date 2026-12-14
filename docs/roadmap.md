# Portfolio Project Roadmap & Milestone Tracker

> **For Humans & Agents:** Update this file whenever a task or milestone is completed and verified. Checkboxes (`[x]`) indicate verified deliverables.

## Current Status
- **Active Phase:** Phase 3 Complete (`Frontend Bento Hub + Contact API`) → Ready for Phase 4 (`Pulumi Infra + CI/CD`)
- **Design Direction:** Direction 3 — Interactive Bento Hub (`React 18 + TypeScript + Vite + CSS Variables`) + Tiny Serverless Contact API (`ARM64 Python 3.13 Lambda + Amazon SES + Stateless SHA-256 Proof-of-Work`)
- **Domain:** `pavel.stsefanovich.com`

---

## Phase 1: Minimal Public-Safe Git Bootstrap (`portfolio`)
- [x] Initialize `git` repository on `main` branch (`/home/pavel/workshop/portfolio`)
- [x] Expand `.gitignore` to exclude `_ref/`, Python/`uv` caches, Node/`dist`, `.env*`, and editor files
- [x] Create public-safe `README.md`, `AGENTS.md`, `docs/architecture.md`, and `docs/roadmap.md` with zero PII, secrets, or hardcoded AWS Account IDs

---

## Phase 2: `cloud-foundation` Sanitization & GitHub OIDC Role
- [x] Created `sanitize-and-portfolio-oidc` branch in `cloud-foundation`, externalized `AWS_ACCOUNT_ID` and `BILLING_ALERT_EMAIL` via `get_env()` (`.env.example`), and scrubbed hardcoded account IDs from docs
- [x] Added least-privilege `portfolio` GitHub OIDC deploy role (`global-us-east-1-iam-portfolio-deploy`) to `cloud-foundation/live/aws/workloads/_global/github-oidc/terragrunt.hcl`
- [ ] Add `cognito-idp:*` permission to `portfolio` OIDC role in `cloud-foundation`, verify zero infrastructure drift (`terragrunt run --all plan`), and apply `_global/github-oidc` from workstation before Phase 4 deploy

---

## Phase 3: Frontend Bento Hub (`frontend/`) & Contact / Field Notes API (`backend/`)
- [x] Create root `Makefile` (`sync`, `dev`, `stop-dev`, `seed-notes`, `build-lambda`, `lint`, `test`, `build`) and `.env.example`
- [x] Implement `backend/` (Python 3.13 + `uv`): config, stateless HMAC SHA-256 Proof-of-Work, honeypot + timing + Pydantic validation, Amazon SES mailer, Cognito OIDC JWKS owner guard (`PyJWT`), SSRF-safe URL/YouTube preview fetcher, S3/local Field Notes chunk publisher, and `pytest` unit suite
- [x] Implement `frontend/` (React 18 + TS + Vite + CSS Variables + `lucide-react`): Pure Option A Interactive Bento Hub (Hero + Craft, full-width Architecture Strip, 4 GitHub repo cards), Dark/Light theme switcher, DRY S3-backed Field Notes with thumbnails & `IntersectionObserver` infinite scroll, dedicated protected `/owner` (`/admin`) PKCE login & Note composer, Contact Modal with Web Worker PoW, and `vitest` unit suite

---

## Phase 4: Pulumi Infrastructure (`infra/`) & CI/CD (`.github/workflows/`)
- [ ] Implement `infra/` (`Pulumi.yaml`, `Pulumi.prod.yaml`, `config.py`, `components/{storage,auth,email,api,cdn}.py`) with private S3 web & Field Notes content buckets, Cognito single-owner User Pool + Hosted UI domain, CloudFront OAC (`/`, `/feed/*`, `/thumbs/*`, `/api/*`), JS 2.0 SPA rewrite, Security Headers policy, throttled HTTP API Gateway v2, ARM64 Lambda, 7-day CloudWatch Log Groups, SES Route 53 DKIM records, and `pavel.stsefanovich.com` A/AAAA Alias
- [ ] Add `.github/workflows/ci.yml` and `.github/workflows/deploy.yml` using passwordless AWS OIDC

---

## Phase 5: First Production Deploy (`pavel.stsefanovich.com`) & Smoke Test
- [ ] Build `backend/.lambda-build/` (`make build-lambda`), initialize Pulumi `prod` stack with KMS secrets (`contactRecipientEmail`, `powHmacSecret`), run `pulumi preview` and `pulumi up`
- [ ] Build `frontend/dist/`, sync to S3 with immutable asset cache headers, and invalidate CloudFront `/*`
- [ ] Verify single recipient email in Amazon SES Sandbox and smoke-test `https://pavel.stsefanovich.com` (Bento UI, Dark/Light mode, `/api/health`, Contact Modal PoW submission → Gmail inbox delivery with `Reply-To`, and 7-day CloudWatch Log Groups)
