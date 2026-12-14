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
- **Protected Owner Login (`/owner` / `/admin`, `src/logic/oidcAuth.ts`):** No public login link is shown to visitors. Navigating directly to `/owner` (or `/admin`) triggers Cognito Hosted UI PKCE (`id_token` Bearer auth) in prod, or a local dev owner gate in `make dev`, unlocking **Add / Edit / Delete Note** controls.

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
