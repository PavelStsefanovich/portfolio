# Portfolio Website (`pavel.stsefanovich.com`) — Agent & Contributor Instructions

This repository contains the source code and Pulumi (Python) infrastructure for **Pavel Stsefanovich's personal engineering website** (`https://pavel.stsefanovich.com`).

> **Important Context Links:**
> - Operations Runbook (Deploy, Notes Sync, Destroy): [docs/operations.md](docs/operations.md)
> - System Architecture & Contracts: [docs/architecture.md](docs/architecture.md)
> - Project Plan & Milestone Tracker: [docs/roadmap.md](docs/roadmap.md)

---

## 1. Architectural Invariants (Must Always Be Followed)

1. **Strict Separation of Config, Data, Logic, and Transport/UI:**
   - **Config (`backend/config/`, `backend/src/portfolio_api/config/`, `frontend/src/config/`, `infra/config.py`):** Environment variables, YAML settings, theme defaults, and Pulumi stack parameters only. Never hardcode environment-specific values or secrets inside business logic.
   - **Data (`backend/src/portfolio_api/data/`, `frontend/src/data/`):** Pydantic schemas, storage/mailer adapters (`LocalContactMailer` / `SesContactMailer`, `LocalNotesStorage` / `S3NotesStorage`), TypeScript interfaces, and static site content (`frontend/src/data/siteContent.ts`). Keep presentation components free of hardcoded copy, and keep dynamic Field Notes posts/thumbnails out of git.
   - **Logic (`backend/src/portfolio_api/logic/`, `frontend/src/logic/`):** Pure domain logic (stateless HMAC-signed SHA-256 Proof-of-Work generation/verification, honeypot/timing validation, SSRF-safe URL/YouTube preview fetcher, Field Notes chunk publishing, zero-flash theme management, Web Worker PoW solver, OIDC PKCE helpers, and API clients).
   - **Transport/UI (`backend/src/portfolio_api/api/`, `frontend/src/ui/`):** Thin FastAPI routers (`GET /api/health`, `GET /api/contact/challenge`, `POST /api/contact`, `GET /api/auth/me`, `POST /api/admin/notes/preview`, `POST/PATCH/DELETE /api/admin/notes*`) with OIDC JWKS `require_owner` guard (`api/auth.py`), and React Interactive Bento Hub components (`FieldNotesSection`, `NoteEditorModal`, `ContactModal`, `/owner` route) + semantic CSS tokens.
2. **Public-Repository Sanitization Invariant (Zero PII / Zero Account IDs in Git):**
   - This repository is **public on GitHub** as an engineering showcase.
   - **Never** commit `_ref/`, `.local-data/`, personal phone numbers, personal email addresses (including recipient Gmail addresses), AWS Account IDs, or plaintext secrets anywhere in tracked files.
   - `infra/config.py` must resolve `aws_account_id` dynamically at runtime via `aws.get_caller_identity()`.
   - Sensitive runtime inputs (`contactRecipientEmail`, `ownerEmail`, `powHmacSecret`) must be stored strictly as **Pulumi KMS-encrypted secrets** (`awskms://alias/global-us-east-1-pulumi-state?region=us-east-1`) or passed via GitHub Actions Secrets—never in plaintext config or frontend bundles.
3. **Two-Layer Infrastructure Boundary & Naming Conventions:**
   - **Foundational Infra (`cloud-foundation`, Terragrunt + OpenTofu):** Owns the `stsefanovich.com` Route 53 Hosted Zone, wildcard `*.stsefanovich.com` ACM certificate (`us-east-1`), shared Pulumi S3 state bucket, KMS key for Pulumi secrets, and GitHub OIDC deploy roles. Publishes IDs/ARNs via AWS SSM Parameter Store (`/global/us-east-1/cloud-foundation/...`).
   - **Application Infra (`infra/` in this repo — Pulumi Python):** Uses S3 state backend (`pulumi login s3://<aws_account_id>-us-east-1-pulumi-state/portfolio`) and AWS KMS secrets (`awskms://alias/global-us-east-1-pulumi-state?region=us-east-1`).
   - **Resource Naming Conventions:**
     - **S3 Buckets:** `${aws_account_id}-${aws_region}-${env}-portfolio-<purpose>` (e.g., `${aws_account_id}-${aws_region}-${env}-portfolio-web-assets`, `${aws_account_id}-${aws_region}-${env}-portfolio-content`).
     - **Regional / Environment Resources:** `${env}-${aws_region}-<class_or_group>-portfolio-<purpose_or_name>`.
     - **SSM Parameters:** `/${env}/${aws_region}/portfolio/<category>/<parameter_name>`.
4. **Zero Always-On Compute / Zero VPC NAT / Zero 3rd-Party Anti-Bot Costs:**
   - Never attach Lambda to a VPC with a NAT Gateway. AWS service calls (Amazon SES, S3 content bucket, CloudFront invalidations, Cognito JWKS) use least-privilege IAM over AWS's internal network / public TLS endpoints.
   - Never introduce fixed-fee AWS WAF rules or external third-party CAPTCHA scripts/accounts. Bot protection uses HTTP API Gateway throttling + hidden honeypot + minimum fill-time + stateless self-hosted SHA-256 Proof-of-Work.
   - All CloudWatch Log Groups (Lambda, HTTP API Gateway, CloudFront Functions) must declare explicit `7`-day retention.

---

## 2. Workflow & Progress Tracking Rules for Agents

- **Python Package & Environment Management (`uv`):** Always use `uv` (`uv init`, `uv add`, `uv sync`, `uv run`) as the package and virtual environment manager for all Python projects (`backend/` and `infra/`). Never use raw `pip`, `venv`, `pipenv`, or `poetry`.
- **Git Commits:** Never stage or commit changes automatically—leave edits uncommitted for user review unless the user explicitly asks to commit.
- Before starting a new task or session, read [docs/roadmap.md](docs/roadmap.md) to check current progress.
- Whenever a task or milestone is completed and verified with automated tests, update the corresponding checkboxes in [docs/roadmap.md](docs/roadmap.md).
- Keep [docs/architecture.md](docs/architecture.md) synchronized whenever architectural contracts change.
