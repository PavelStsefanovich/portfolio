# Portfolio Architecture & Cross-Repo Contracts (`pavel.stsefanovich.com`)

## 1. System Topology

The portfolio application follows a two-layer cloud topology: shared foundational infrastructure in `cloud-foundation` (Terragrunt + OpenTofu) exports DNS, TLS, state storage, and OIDC contracts via AWS SSM Parameter Store, while `portfolio/infra` (Pulumi Python) provisions the edge-cached static frontend, S3-backed Field Notes content storage, single-owner Cognito PKCE auth, and minimal serverless API with zero always-on compute or VPC/NAT overhead.

```mermaid
flowchart LR
  Visitor["Visitor Browser"] -->|HTTPS TLS 1.3| CF["CloudFront CDN\npavel.stsefanovich.com"]
  CF -->|"/* (JS 2.0 SPA Rewrite)"| WebS3["Private S3 Web Bucket (OAC)\n<aws_account_id>-us-east-1-prod-portfolio-web-assets"]
  CF -->|"/feed/* & /thumbs/*"| ContentS3["Private S3 Content Bucket (OAC)\n<aws_account_id>-us-east-1-prod-portfolio-content"]
  CF -->|"/api/* (CachingDisabled)"| APIGW["HTTP API Gateway v2\nThrottled (2 req/s, burst 5)"]
  APIGW --> Lambda["Python 3.13 ARM64 Lambda\nContact PoW + Owner Notes API"]
  Lambda -->|SendEmail| SES["Amazon SES (us-east-1)\nnoreply@stsefanovich.com"]
  Lambda -->|Write Feed & Thumbs| ContentS3
  Lambda -.->|JWKS Verify| Cognito["Cognito User Pool\n(Single Owner, No Self-Signup)"]

  subgraph Foundation ["cloud-foundation (OpenTofu + SSM)"]
    R53["Route 53 Zone\nstsefanovich.com"]
    ACM["Wildcard ACM Cert\n*.stsefanovich.com"]
    State["Pulumi S3 State + KMS"]
    OIDC["GitHub OIDC Role\niam-portfolio-deploy"]
  end

  Foundation -.->|SSM Parameter Store| Pulumi["portfolio/infra\nPulumi (Python 3.13 + uv)"]
  Pulumi --> CF
  Pulumi --> WebS3
  Pulumi --> ContentS3
  Pulumi --> APIGW
  Pulumi --> Lambda
  Pulumi --> SES
  Pulumi --> Cognito
  Pulumi --> R53Alias["Route 53 A/AAAA Alias\npavel.stsefanovich.com"]
```

---

## 2. Frontend Architecture (`frontend/` — Interactive Bento Hub)

- **Stack:** Lightweight **React 18 + TypeScript + Vite + CSS Custom Properties** + `lucide-react` icons, keeping the runtime footprint small and first paint near-instant.
- **Data-Driven Static Showcase (`src/data/siteContent.ts`):** `PROFILE`, `CRAFT_ITEMS`, the interactive "How This Site Runs" strip, and fallback Featured Repositories live in a typed data module decoupled from JSX. Once edited in owner mode, live `profile`, `craft` (4-item snapshot), and `repos` are stored together privately in `feed/site-config.json` inside the `content` S3 bucket and embedded into public `feed/manifest.json` so each card consumes its own slice.
- **DRY Field Notes Feed (`src/ui/components/FieldNotesSection.tsx`):**
  - Dynamic posts (`manifest.json`, `page-N.json`) and cached YouTube/OpenGraph thumbnails (`/thumbs/*`) are **never committed to git**—they are read directly from CloudFront-cached S3 (`/feed/*`, `/thumbs/*`) with zero Lambda invocations for public visitors.
  - Supports tag filtering, `16:9` thumbnail previews (with graceful domain fallback), pinned-first ordering (newest top-left by default), and true browser-scroll infinite loading via `IntersectionObserver`.
- **Zero-Flash Theme System (`src/config/themes.ts`, `src/logic/theme.ts`):** Dark-first Bento Hub with Light/Dark mode toggle persisted in `localStorage` and applied before React mounts.
- **Protected Owner Login (`/owner` / `/admin`, `src/logic/oidcAuth.ts`):** No public login link is shown to visitors. Navigating directly to `/owner` (or `/admin`) triggers Cognito Hosted UI PKCE (`id_token` Bearer auth) in prod, or a local dev owner gate in `make dev`, unlocking **Edit Profile**, **Edit Current Craft**, **Add / Edit / Delete / Pin / Reorder (native HTML5 drag-and-drop + arrow nudges with batched Save)** for Featured Repositories and Field Notes, and a unified **`Export` / `Import`** (`portfolio-config.json`) toolbar in `BentoHeader` (alongside `Sign out` and dimmed red owner-mode card borders).

---

## 3. Contact & Field Notes API (`backend/`)

Designed for **\$0/mo maintenance**, **zero database tables**, and **zero third-party CAPTCHA scripts or external accounts**:

- **Public Contact Endpoints:**
  - `GET /api/health` — liveness check.
  - `GET /api/contact/challenge` — short-lived, stateless HMAC-SHA256 Proof-of-Work challenge.
  - `POST /api/contact` — enforces API Gateway edge throttling, hidden honeypot (`website_url`), minimum fill-time, stateless SHA-256 Proof-of-Work, URL-count spam filter, and Pydantic field validation before delivering via Amazon SES (`Reply-To` visitor).
- **Owner-Authenticated Portfolio Config, Field Notes & Featured Repositories Endpoints (`require_owner`):**
  - `GET /api/auth/me` — verifies Cognito OIDC JWT (`PyJWT` + JWKS) against KMS-configured `owner_email` (or local `dev` bypass when `allow_dev_auth_bypass=True` and `environment=="dev"`).
  - `GET /api/admin/config/export`, `POST /api/admin/config/import` — exports/imports the single aggregated `portfolio-config.json` (`{ version, kind, exported_at, profile, craft, repos, notes }`) supporting full or partial updates and `merge`/`replace` modes with one atomic `/feed/*` publish + CloudFront invalidation.
  - `PUT /api/admin/profile`, `PUT /api/admin/craft` — updates `PROFILE` keys and the fixed 4-item Current Craft card inside private `feed/site-config.json`, embedded into public `feed/manifest.json`.
  - `POST /api/admin/notes/preview` — SSRF-safe HTTP fetcher (rejects private/loopback/link-local IPs across initial URL and redirect hops) extracting YouTube oEmbed / `og:title` / `og:image`.
  - `POST /api/admin/notes`, `PATCH /api/admin/notes/{id}`, `DELETE /api/admin/notes/{id}`, `PUT /api/admin/notes/reorder` — stores thumbnails in S3/local storage, supports `pinned` repositioning, newest-first default placement within each pin group, and manual ordering (enforcing pinned-first and preserving unloaded page items).
  - `POST /api/admin/repos`, `PATCH /api/admin/repos/{id}`, `DELETE /api/admin/repos/{id}`, `PUT /api/admin/repos/reorder` — mirrors Field Notes CRUD, pinning, and ordering inside private `feed/site-config.json` embedded into public `feed/manifest.json` (zero extra infra or IAM changes).

---

## 4. Foundational SSM & Pulumi State Contracts

- **Consumed `cloud-foundation` SSM Parameters:**
  - `/global/us-east-1/cloud-foundation/dns/stsefanovich.com/zone_id`
  - `/global/us-east-1/cloud-foundation/acm/stsefanovich.com/wildcard_cert_arn`
- **Pulumi State & Secrets:**
  - State backend: `s3://<aws_account_id>-us-east-1-pulumi-state/portfolio`
  - Secrets provider: `awskms://alias/global-us-east-1-pulumi-state?region=us-east-1`
- **Public-Safe Guardrail:** `aws_account_id` is resolved dynamically via `aws.get_caller_identity()`; `contactRecipientEmail`, `ownerEmail`, and `powHmacSecret` live strictly in encrypted Pulumi secrets or CI secrets.

---

## 5. Infrastructure, App-CD OIDC & Runtime Environment Contract

### App-CD vs. Infra-Ops Security Boundary
- **Supporting Infrastructure (`infra/` — Pulumi Python):** Managed **strictly manually from the owner's workstation** (`make preview`, `make deploy-infra`, `make destroy`) using local AWS admin credentials.
- **Application CD (`.github/workflows/deploy.yml` — manual `workflow_dispatch` gate):** Uses the minimal **`global-us-east-1-iam-portfolio-deploy`** OIDC role (5 least-privilege statements only):
  - **OIDC trust:** `StringEquals` on `aud = sts.amazonaws.com` and GitHub's immutable subject `repo:PavelStsefanovich@<owner_id>/portfolio@<repo_id>:environment:prod` (`use_immutable_subject: true`, `allow_any_subject = false`).
  - **Workflow hardening:** Top-level `permissions: { contents: read }`; `id-token: write` scoped strictly to `jobs.deploy` (`environment: prod`, restricted to `main`); all third-party Actions pinned to full 40-char `node24` commit SHAs; Python pinned to `3.13`.
  - **Allowed AWS actions:**
    1. Read-only SSM under `/prod/us-east-1/portfolio/*`.
    2. `s3:ListBucket` on `<aws_account_id>-us-east-1-prod-portfolio-web-assets`.
    3. `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on `<aws_account_id>-us-east-1-prod-portfolio-web-assets/*` (zero access to `portfolio-content`).
    4. `lambda:UpdateFunctionCode`, `GetFunction`, `GetFunctionConfiguration` on `prod-us-east-1-api-portfolio-fastapi` (no `UpdateFunctionConfiguration`).
    5. `cloudfront:CreateInvalidation`, `GetInvalidation` on `distribution/*` conditioned on `aws:ResourceTag/Project = "portfolio"` and `aws:ResourceTag/Environment = "prod"`.
  - **Zero** `iam:*`, `iam:PassRole`, Pulumi state/KMS, Cognito, SES, Route 53, API Gateway, or CloudWatch Logs permissions exist in the CI/CD role.
- **Published Non-Secret SSM Parameters (`/prod/us-east-1/portfolio/...`):**
  - `storage/web_bucket_name`, `storage/content_bucket_name`
  - `auth/user_pool_id`, `auth/user_pool_client_id`, `auth/cognito_domain`
  - `cdn/distribution_id`

### Lambda Runtime Environment Variables (`backend/src/portfolio_api/config/settings.py`)

| Variable | Production Value / Source | Notes |
| :--- | :--- | :--- |
| `PORTFOLIO_ENV` | `"prod"` | Loads `backend/config/prod.yaml` |
| `PORTFOLIO_MAILER_BACKEND` | `"ses"` | Uses `SesContactMailer` |
| `PORTFOLIO_NOTES__STORAGE_BACKEND` | `"s3"` | Uses `S3NotesStorage` |
| `PORTFOLIO_AUTH__ALLOW_DEV_AUTH_BYPASS` | `"false"` | Explicitly locked `false` in AWS |
| `PORTFOLIO_AUTH__OWNER_EMAIL` | Pulumi KMS secret (`ownerEmail`) | Single authorized Cognito email |
| `PORTFOLIO_CONTACT__RECIPIENT_EMAIL` | Pulumi KMS secret (`contactRecipientEmail`) | Destination inbox for contact form |
| `PORTFOLIO_CONTACT__SENDER_EMAIL` | `"noreply@stsefanovich.com"` | Verified SES domain sender |
| `PORTFOLIO_POW__HMAC_SECRET` | Pulumi KMS secret (`powHmacSecret`) | Stateless PoW signing key |
| `PORTFOLIO_AWS__REGION` | `"us-east-1"` | AWS region for SES/S3/Cognito/CF |
| `PORTFOLIO_AWS__CONTENT_BUCKET_NAME` | `storage.content_bucket.bucket` | Private S3 Field Notes bucket |
| `PORTFOLIO_AWS__CLOUDFRONT_DISTRIBUTION_ID_SSM_PARAM` | `"/prod/us-east-1/portfolio/cdn/distribution_id"` | Lazy SSM lookup in `S3NotesStorage` for `/feed/*` invalidation |
| `PORTFOLIO_AWS__COGNITO_USER_POOL_ID` | `auth.user_pool.id` | Derives OIDC issuer & JWKS URL |
| `PORTFOLIO_AWS__COGNITO_CLIENT_ID` | `auth.user_pool_client.id` | Expected JWT audience (`aud`) |

### Frontend Vite Build-Time Variables (`frontend/src/config/env.ts`)
- `VITE_API_BASE_URL=/api`
- `VITE_COGNITO_DOMAIN` (read from `/prod/us-east-1/portfolio/auth/cognito_domain` in `deploy.yml`, or Pulumi output `cognito_domain` in `make deploy-frontend`, e.g., `stsefanovich-portfolio-prod.auth.us-east-1.amazoncognito.com`)
- `VITE_COGNITO_CLIENT_ID` (read from `/prod/us-east-1/portfolio/auth/user_pool_client_id` in `deploy.yml`, or Pulumi output `cognito_user_pool_client_id` in `make deploy-frontend`)

### CloudFront Routing, Security & S3 OAC Rules
- **`/*` (Default Behavior → `web-assets` S3 OAC):** AWS-managed `CachingOptimized` + `SecurityHeadersPolicy` (`67f7725c-6f97-4210-82d7-5512b31e9d03`) + JS 2.0 `viewer-request` SPA rewrite (rewriting extensionless routes such as `/owner`, `/admin`, and `/callback` to `/index.html`).
- **`/feed/*` (`content` S3 OAC):** JS 2.0 `viewer-request` allowlist that serves only `/feed/manifest.json` and `/feed/page-*.json` via OAC and **blocks `/feed/items.json`, `/feed/site-config.json`, and any legacy private JSON keys** directly at the edge (`404`, matching `LocalNotesStorage.read_public_feed_file`).
- **`/thumbs/*` (`content` S3 OAC):** `CachingOptimized` read-only via OAC.
- **`/api/*` (HTTP API Gateway v2):** `CachingDisabled` + `AllViewerExceptHostHeader` origin request policy; HTTP API Gateway `$default` stage configured with throttling (`throttling_rate_limit=2.0`, `throttling_burst_limit=5`).
- **Explicit 7-Day CloudWatch Log Groups:** Provision explicit `LogGroup(retention_in_days=7)` for Lambda (`/aws/lambda/...`), HTTP API Gateway JSON access logs (`/aws/apigateway/...`), and CloudFront Functions (`/aws/cloudfront/function/...` in `us-east-1`).

### Cognito Single-Owner Pool Contract
- `allow_admin_create_user_only=True` (zero public self-signup), `UserPoolDomain` with opaque prefix `stsefanovich-portfolio-prod` (configurable), public PKCE client (`generate_secret=False`), callback `https://pavel.stsefanovich.com/callback`, logout `https://pavel.stsefanovich.com`.

### Lambda IAM & Avoiding Pulumi `api` ↔ `cdn` Circular Dependency
- **Lambda IAM permissions:**
  - CloudWatch Logs (`logs:CreateLogStream`, `logs:PutLogEvents` on explicit 7-day Log Group)
  - Amazon SES (`ses:SendEmail` scoped to account/region identities with `ses:FromAddress` condition matching `noreply@stsefanovich.com`)
  - S3 Content Bucket (`s3:ListBucket` on `content_bucket.arn`; `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on `content_bucket.arn/feed/*` & `content_bucket.arn/thumbs/*`)
  - SSM Parameter Store (`ssm:GetParameter` on `/{env}/{region}/portfolio/cdn/distribution_id`)
  - CloudFront Invalidation (`cloudfront:CreateInvalidation` scoped to `distribution.arn`, attached in `cdn.py`)
- **Pulumi Cycle Avoidance:** Because `cdn.py` consumes `api.api_endpoint` (`http-api` origin), `api.py` **must not** reference `cdn.distribution` directly. Instead:
  1. `api.py` sets `PORTFOLIO_AWS__CLOUDFRONT_DISTRIBUTION_ID_SSM_PARAM` (`/{env}/{region}/portfolio/cdn/distribution_id`) and grants `ssm:GetParameter` on that parameter; `S3NotesStorage` resolves and caches it lazily on first feed publish.
  2. `cdn.py` writes `/{env}/{region}/portfolio/cdn/distribution_id` and attaches the `cloudfront:CreateInvalidation` inline `RolePolicy` to `api.lambda_role.id` after `cloudfront.Distribution` is created.
