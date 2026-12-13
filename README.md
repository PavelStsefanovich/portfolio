# Portfolio Website (`pavel.stsefanovich.com`)

Personal engineering website for **Pavel Stsefanovich** (*Senior DevOps, DevSecOps & AI Platform Engineer*), built with a snappy **Interactive Bento Hub** frontend and a tiny, zero-maintenance serverless contact backend on AWS.

> **Documentation:**
> - System Architecture & Contracts: [docs/architecture.md](docs/architecture.md)
> - Project Plan & Milestone Tracker: [docs/roadmap.md](docs/roadmap.md)
> - Agent & Contributor Guidelines: [AGENTS.md](AGENTS.md)

---

## Overview

- **Frontend (`frontend/`):** Lightweight React 18 + TypeScript + Vite + CSS Custom Properties + `lucide-react` icons, featuring an Interactive Bento Hub layout, Dark/Light theme support, curated GitHub project showcase cards, and a privacy-safe Contact Modal.
- **Contact API (`backend/`):** Minimal Python 3.13 (`uv`) FastAPI + Mangum AWS Lambda (`arm64`) delivering contact submissions via **Amazon SES** (`Reply-To` sender), protected by API Gateway throttling, a hidden honeypot, minimum fill-time checks, and a stateless **self-hosted SHA-256 Proof-of-Work** challenge (zero third-party scripts or external CAPTCHA accounts, \$0/mo).
- **Application Infra (`infra/`):** Pulumi (Python 3.13 + `uv`) consuming shared Route 53, wildcard ACM, KMS, and Pulumi state contracts from `cloud-foundation` via AWS SSM Parameter Store—provisioning CloudFront OAC, private S3 web hosting, JS 2.0 edge rewrite, throttled HTTP API Gateway v2, ARM64 Lambda, and SES Route 53 DKIM records with zero VPC/NAT costs.

---

## Repository Layout

```text
portfolio/
├── frontend/          # React + TypeScript + Vite Interactive Bento Hub UI
├── backend/           # Python 3.13 ARM64 Lambda (contact PoW challenge + SES delivery)
├── infra/             # Pulumi (Python 3.13) AWS infrastructure components
├── docs/              # Architecture specs & milestone roadmap
├── .github/workflows/ # CI checks & passwordless AWS OIDC deployment
├── AGENTS.md          # Architectural invariants & agent workflow rules
└── Makefile           # Unified local dev, lint, test, and build targets
```

---

## Quick Start *(Coming in Phase 3–4)*

1. Review [docs/architecture.md](docs/architecture.md) and [docs/roadmap.md](docs/roadmap.md).
2. Local development and AWS deployment commands (`make sync`, `make dev`, `make lint`, `make test`, `make build-lambda`, `make build`) will be added as Phase 3–4 milestones are implemented.
