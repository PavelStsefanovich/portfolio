# Portfolio Architecture & Cross-Repo Contracts (`pavel.stsefanovich.com`)

## 1. System Topology

The portfolio application follows a two-layer cloud topology: shared foundational infrastructure in `cloud-foundation` (Terragrunt + OpenTofu) exports DNS, TLS, state storage, and OIDC contracts via AWS SSM Parameter Store, while `portfolio/infra` (Pulumi Python) provisions the edge-cached static frontend and minimal serverless contact API with zero always-on compute or VPC/NAT overhead.

```mermaid
flowchart LR
  Visitor["Visitor Browser"] -->|HTTPS TLS 1.3| CF["CloudFront CDN\npavel.stsefanovich.com"]
  CF -->|"/* (JS 2.0 SPA Rewrite)"| S3["Private S3 Bucket (OAC)\n<aws_account_id>-us-east-1-prod-portfolio-web-assets"]
  CF -->|"/api/* (CachingDisabled)"| APIGW["HTTP API Gateway v2\nThrottled (2 req/s, burst 5)"]
  APIGW --> Lambda["Python 3.13 ARM64 Lambda\nContact Validator + PoW"]
  Lambda -->|SendEmail| SES["Amazon SES (us-east-1)\nnoreply@stsefanovich.com"]

  subgraph Foundation ["cloud-foundation (OpenTofu + SSM)"]
    R53["Route 53 Zone\nstsefanovich.com"]
    ACM["Wildcard ACM Cert\n*.stsefanovich.com"]
    State["Pulumi S3 State + KMS"]
    OIDC["GitHub OIDC Role\niam-portfolio-deploy"]
  end

  Foundation -.->|SSM Parameter Store| Pulumi["portfolio/infra\nPulumi (Python 3.13 + uv)"]
  Pulumi --> CF
  Pulumi --> S3
  Pulumi --> APIGW
  Pulumi --> Lambda
  Pulumi --> SES
  Pulumi --> R53Alias["Route 53 A/AAAA Alias\npavel.stsefanovich.com"]
```

---

## 2. Frontend Architecture (`frontend/` — Direction 3: Interactive Bento Hub)

- **Stack:** Lightweight **React 18 + TypeScript + Vite + CSS Custom Properties** + `lucide-react` icons, keeping the runtime footprint small and first paint near-instant.
- **Data-Driven Content (`src/data/siteContent.ts`):** Bio summary, craft focus tiles, featured GitHub repositories (`portfolio`, `password-manager`, `lib_powershell`, `cloud-foundation`), architecture overview tile, and contact topic options live in a typed data module decoupled from JSX.
- **Zero-Flash Theme System (`src/config/themes.ts`, `src/logic/theme.ts`):** Dark-first Bento Hub with Light/Dark mode toggle persisted in `localStorage` and applied before React mounts.
- **Privacy-Safe Contact Modal:** Exposes zero raw email addresses or phone numbers in client code. Opens a structured Contact Modal (`Name*`, `Email*`, `Topic/Reason*`, `Company/Org`, `Message*`) paired with a background Web Worker solving the stateless SHA-256 Proof-of-Work challenge.

---

## 3. Contact API & Zero-3rd-Party Anti-Bot Architecture (`backend/`)

Designed for **\$0/mo maintenance**, **zero database tables**, and **zero third-party CAPTCHA scripts or external accounts**:

- **`GET /api/health`:** Lightweight liveness check.
- **`GET /api/contact/challenge`:** Issues a short-lived, stateless HMAC-SHA256-signed Proof-of-Work challenge (`salt`, `difficulty`, `expires_at`, `signature`) requiring no database state.
- **`POST /api/contact`:** Enforces layered bot and spam protection before sending an email:
  1. **HTTP API Gateway Throttling:** Edge rate/burst limit (`2 req/sec`, burst `5`) drops automated floods before Lambda invocation.
  2. **Hidden Honeypot & Minimum Fill-Time:** Rejects requests populating the hidden trap field or submitted unrealistically fast after challenge issuance.
  3. **Stateless SHA-256 Proof-of-Work Verification:** Verifies HMAC signature, challenge expiration, and leading-zero SHA-256 digest proof solved by the visitor's browser Web Worker.
  4. **Strict Schema Validation:** Enforces required structured fields, length bounds, and URL-count limits via Pydantic.
  5. **Amazon SES Delivery:** Sends formatted email from `noreply@stsefanovich.com` (DKIM-verified in Route 53) to the KMS-encrypted recipient secret with `Reply-To` set to the visitor's email. Local dev mode logs submissions locally without requiring AWS credentials.

---

## 4. Foundational SSM & Pulumi State Contracts

- **Consumed `cloud-foundation` SSM Parameters:**
  - `/global/us-east-1/cloud-foundation/dns/stsefanovich.com/zone_id`
  - `/global/us-east-1/cloud-foundation/acm/stsefanovich.com/wildcard_cert_arn`
- **Pulumi State & Secrets:**
  - State backend: `s3://<aws_account_id>-us-east-1-pulumi-state/portfolio`
  - Secrets provider: `awskms://alias/global-us-east-1-pulumi-state?region=us-east-1`
- **Public-Safe Guardrail:** `aws_account_id` is resolved dynamically via `aws.get_caller_identity()`; `contactRecipientEmail` and `powHmacSecret` live strictly in encrypted Pulumi secrets or CI secrets.
