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
- **Data-Driven Static Showcase (`src/data/siteContent.ts`):** Bio summary, Current Craft focus, interactive "How This Site Runs" strip, and featured GitHub repositories (`portfolio`, `cloud-foundation`, `password-manager`, `lib_powershell`) live in a typed data module decoupled from JSX.
- **DRY Field Notes Feed (`src/ui/components/FieldNotesSection.tsx`):**
  - Dynamic posts (`manifest.json`, `page-N.json`) and cached YouTube/OpenGraph thumbnails (`/thumbs/*`) are **never committed to git**—they are read directly from CloudFront-cached S3 (`/feed/*`, `/thumbs/*`) with zero Lambda invocations for public visitors.
  - Supports tag filtering, `16:9` thumbnail previews (with graceful domain fallback), and true browser-scroll infinite loading via `IntersectionObserver`.
- **Zero-Flash Theme System (`src/config/themes.ts`, `src/logic/theme.ts`):** Dark-first Bento Hub with Light/Dark mode toggle persisted in `localStorage` and applied before React mounts.
- **Protected Owner Login (`/owner` / `/admin`, `src/logic/oidcAuth.ts`):** No public login link is shown to visitors. Navigating directly to `/owner` (or `/admin`) triggers Cognito Hosted UI PKCE (`id_token` Bearer auth) in prod, or a local dev owner gate in `make dev`, unlocking **Add / Edit / Delete Note** controls (`Sign out` lives in `BentoHeader`).

---

## 3. Contact & Field Notes API (`backend/`)

Designed for **\$0/mo maintenance**, **zero database tables**, and **zero third-party CAPTCHA scripts or external accounts**:

- **Public Contact Endpoints:**
  - `GET /api/health` — liveness check.
  - `GET /api/contact/challenge` — short-lived, stateless HMAC-SHA256 Proof-of-Work challenge.
  - `POST /api/contact` — enforces API Gateway edge throttling, hidden honeypot (`website_url`), minimum fill-time, stateless SHA-256 Proof-of-Work, URL-count spam filter, and Pydantic field validation before delivering via Amazon SES (`Reply-To` visitor).
- **Owner-Authenticated Field Notes Endpoints (`require_owner`):**
  - `GET /api/auth/me` — verifies Cognito OIDC JWT (`PyJWT` + JWKS) against KMS-configured `owner_email` (or local `dev` bypass when `allow_dev_auth_bypass=True` and `environment=="dev"`).
  - `POST /api/admin/notes/preview` — SSRF-safe HTTP fetcher (rejects private/loopback/link-local IPs across initial URL and redirect hops) extracting YouTube oEmbed / `og:title` / `og:image`.
  - `POST /api/admin/notes`, `PATCH /api/admin/notes/{id}`, `DELETE /api/admin/notes/{id}` — stores thumbnails in S3/local storage and republishes static `manifest.json` + chunked `page-N.json` files (triggering a `/feed/*` CloudFront invalidation in prod).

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

## 5. Phase 4 Infrastructure & Runtime Environment Contract

> **Sibling Reference:** Mirror the modular Pulumi Python (`uv`) and GitHub Actions patterns from `/home/pavel/workshop/family/infra/` and `/home/pavel/workshop/family/.github/workflows/`.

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
- `VITE_COGNITO_DOMAIN` (Pulumi output `cognito_domain`, e.g., `stsefanovich-portfolio-prod.auth.us-east-1.amazoncognito.com`)
- `VITE_COGNITO_CLIENT_ID` (Pulumi output `cognito_user_pool_client_id`)

### CloudFront Routing, Security & S3 OAC Rules
- **`/*` (Default Behavior → `web-assets` S3 OAC):** AWS-managed `CachingOptimized` + `SecurityHeadersPolicy` (`67f7725c-6f97-4210-82d7-5512b31e9d03`) + JS 2.0 `viewer-request` SPA rewrite (rewriting extensionless routes such as `/owner`, `/admin`, and `/callback` to `/index.html`).
- **`/feed/*` (`content` S3 OAC):** JS 2.0 `viewer-request` guard that **blocks `/feed/items.json`** (returns `404` status response directly at the edge, matching `LocalNotesStorage.read_public_feed_file`) while serving `/feed/manifest.json` and `/feed/page-*.json` via OAC.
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
