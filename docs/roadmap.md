# Portfolio Project Roadmap & Milestone Tracker

> **For Humans & Agents:** Update this file whenever a task or milestone is completed and verified. Checkboxes (`[x]`) indicate verified deliverables.

## Current Status
- **Active Phase:** Phase 1 Complete (`Minimal Public-Safe Git Bootstrap`) → Ready for User Commit/Push, then Phase 2 (`cloud-foundation` Sanitization & OIDC Role)
- **Design Direction:** Direction 3 — Interactive Bento Hub (`React 18 + TypeScript + Vite + CSS Variables`) + Tiny Serverless Contact API (`ARM64 Python 3.13 Lambda + Amazon SES + Stateless SHA-256 Proof-of-Work`)
- **Domain:** `pavel.stsefanovich.com`

---

## Phase 1: Minimal Public-Safe Git Bootstrap (`portfolio`)
- [x] Initialize `git` repository on `main` branch (`/home/pavel/workshop/portfolio`)
- [x] Expand `.gitignore` to exclude `_ref/`, Python/`uv` caches, Node/`dist`, `.env*`, and editor files
- [x] Create public-safe `README.md`, `AGENTS.md`, `docs/architecture.md`, and `docs/roadmap.md` with zero PII, secrets, or hardcoded AWS Account IDs

---

## Phase 2: `cloud-foundation` Sanitization & GitHub OIDC Role
- [ ] Create a dedicated sanitization branch in `cloud-foundation` removing personal email and AWS Account ID from tracked config/docs while verifying **zero infrastructure drift** (`terragrunt plan`)
- [ ] Add least-privilege `portfolio` GitHub OIDC deploy role (`global-us-east-1-iam-portfolio-deploy`) to `cloud-foundation/live/aws/workloads/_global/github-oidc/terragrunt.hcl` and apply

---

## Phase 3: Frontend Bento Hub (`frontend/`) & Contact API (`backend/`)
- [ ] Create root `Makefile` (`sync`, `dev`, `stop-dev`, `build-lambda`, `lint`, `test`, `build`) and `.env.example`
- [ ] Implement `backend/` (Python 3.13 + `uv`): config, stateless HMAC SHA-256 Proof-of-Work challenge/verification, honeypot + timing + Pydantic validation, Amazon SES mailer + local dev logger, and `pytest` unit suite
- [ ] Implement `frontend/` (React 18 + TS + Vite + CSS Variables + `lucide-react`): Direction 3 Interactive Bento Hub layout, Dark/Light theme switcher, curated GitHub repo showcase (`portfolio`, `password-manager`, `lib_powershell`, `cloud-foundation`), architecture mini-diagram, Web Worker SHA-256 PoW solver, Contact Modal, and `vitest` unit suite

---

## Phase 4: Pulumi Infrastructure (`infra/`) & CI/CD (`.github/workflows/`)
- [ ] Implement `infra/` (`Pulumi.yaml`, `Pulumi.prod.yaml`, `config.py`, `components/{storage,email,api,cdn}.py`) with CloudFront OAC, JS 2.0 SPA rewrite, Security Headers policy, throttled HTTP API Gateway v2, ARM64 Lambda, 7-day CloudWatch Log Groups, SES Route 53 DKIM records, and `pavel.stsefanovich.com` A/AAAA Alias
- [ ] Add `.github/workflows/ci.yml` and `.github/workflows/deploy.yml` using passwordless AWS OIDC

---

## Phase 5: First Production Deploy (`pavel.stsefanovich.com`) & Smoke Test
- [ ] Build `backend/.lambda-build/` (`make build-lambda`), initialize Pulumi `prod` stack with KMS secrets (`contactRecipientEmail`, `powHmacSecret`), run `pulumi preview` and `pulumi up`
- [ ] Build `frontend/dist/`, sync to S3 with immutable asset cache headers, and invalidate CloudFront `/*`
- [ ] Verify single recipient email in Amazon SES Sandbox and smoke-test `https://pavel.stsefanovich.com` (Bento UI, Dark/Light mode, `/api/health`, Contact Modal PoW submission → Gmail inbox delivery with `Reply-To`, and 7-day CloudWatch Log Groups)
