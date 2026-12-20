# Portfolio Operations Runbook (`pavel.stsefanovich.com`)

End-to-end guide for deploying from scratch, publishing updates (App CD via GitHub Actions OIDC or full infra/app via local `make`), importing/exporting/syncing Field Notes, and tearing everything down with **\$0.00/mo leftover AWS cost**.

---

## 1. Minimal Manual Operations (Security-Required Only)

Everything else is automated via Pulumi, `Makefile`, and GitHub Actions OIDC. Only the following five one-time steps require manual action because they involve credentials, secrets, or inbox ownership:

| Step | Why Manual | Frequency |
| :--- | :--- | :--- |
| 1. `cloud-foundation` applied (`_global/*`) | Provisions shared Route 53 zone, `*.stsefanovich.com` ACM cert, Pulumi S3+KMS state backend, and `global-us-east-1-iam-portfolio-deploy` OIDC role | Once per AWS account |
| 2. KMS-encrypted Pulumi secrets (`contactRecipientEmail`, `ownerEmail`, `powHmacSecret`) | Keeps personal emails and PoW HMAC key encrypted with AWS KMS outside plaintext git/chat | Once on stack init (or when rotating) |
| 3. GitHub `prod` environment secret `AWS_ROLE_ARN` + branch guardrail | Binds GitHub Actions App-CD-only OIDC deploy role (`arn:aws:iam::<account_id>:role/global-us-east-1-iam-portfolio-deploy`) and restricts deployments strictly to `main` | Once per GitHub repo |
| 4. Create single Cognito owner user + permanent password | Cognito self-signup is disabled (`allow_admin_create_user_only=True`) so only you can access `/owner` | Once per Cognito pool |
| 5. Click Amazon SES Sandbox recipient verification link | Required by AWS SES Sandbox to allow sending contact form emails to your private inbox | Once per recipient email (until SES production access) |

---

## 2. Deploying Everything From Scratch

### Prerequisites
- Workstation tools: `aws` CLI (authenticated to your target AWS account), `uv`, `node` 22+, `npm`, `pulumi`, `openssl`.
- `cloud-foundation` foundational modules applied (`dns-zones/stsefanovich-com`, `certificates/stsefanovich-com`, `pulumi-state-store`, `github-oidc`).

### Step A — Install Dependencies & Build Lambda
```bash
cd ~/workshop/portfolio
make sync
make lint
make test
```

### Step B — Initialize Pulumi `prod` Stack & Encrypt Secrets
```bash
BUCKET=$(aws ssm get-parameter \
  --region us-east-1 \
  --name "/global/us-east-1/cloud-foundation/pulumi-state/bucket_name" \
  --query "Parameter.Value" \
  --output text)

cd ~/workshop/portfolio/infra
env -u VIRTUAL_ENV pulumi login "s3://${BUCKET}/portfolio"
env -u VIRTUAL_ENV uv run pulumi stack init prod \
  --secrets-provider="awskms://alias/global-us-east-1-pulumi-state?region=us-east-1"

env -u VIRTUAL_ENV uv run pulumi config set --secret contactRecipientEmail "<your-contact-inbox-email>"
env -u VIRTUAL_ENV uv run pulumi config set --secret ownerEmail "<your-cognito-owner-email>"
env -u VIRTUAL_ENV uv run pulumi config set --secret powHmacSecret "$(openssl rand -hex 32)"
```

> **Note:** `Pulumi.prod.yaml` stores only KMS ciphertext (`secure: v1:...`) and is safe to commit to GitHub. Visitors never see `contactRecipientEmail`.

### Step C — Deploy AWS Infrastructure & Frontend
```bash
cd ~/workshop/portfolio
make preview
make deploy-infra
make deploy-frontend
```
*(Or run `make deploy` to execute `lint` → `test` → `deploy-infra` → `deploy-frontend` in one command.)*

### Step D — Provision Single Cognito Owner & Verify SES Recipient
1. **Create your Cognito owner user and set your permanent password** (Cognito requires 12+ characters with uppercase, lowercase, and a number):
   ```bash
   USER_POOL_ID=$(cd ~/workshop/portfolio/infra && env -u VIRTUAL_ENV uv run pulumi stack output cognito_user_pool_id)

   aws cognito-idp admin-create-user \
     --region us-east-1 \
     --user-pool-id "${USER_POOL_ID}" \
     --username "<your-owner-email>" \
     --user-attributes Name=email,Value="<your-owner-email>" Name=email_verified,Value=true

   read -s -p "Permanent Cognito password (12+ chars, upper+lower+number): " PW; echo
   aws cognito-idp admin-set-user-password \
     --region us-east-1 \
     --user-pool-id "${USER_POOL_ID}" \
     --username "<your-owner-email>" \
     --password "${PW}" \
     --permanent
   unset PW
   ```
2. **Verify your contact recipient email in Amazon SES Sandbox:**
   ```bash
   aws ses verify-email-identity \
     --region us-east-1 \
     --email-address "<your-contact-inbox-email>"
   ```
   Open the confirmation email from Amazon SES and click the verification link.
3. **Confirm `stsefanovich.com` SES domain verification:**
   ```bash
   aws ses get-identity-verification-attributes --region us-east-1 --identities stsefanovich.com
   ```
4. **(Optional) Sync your local portfolio config (or import a backup) into production:**
   ```bash
   make sync-config-to-prod
   ```

### Step E — Configure GitHub Actions App CD (Manual Gate)
1. In GitHub → **Settings → Environments → `prod`**:
   - Under **Deployment branches and tags**, restrict deployments strictly to **`main`** (optionally add required reviewers).
   - Under **Environment secrets**, add:
     - Name: `AWS_ROLE_ARN`
     - Value: `arn:aws:iam::<account_id>:role/global-us-east-1-iam-portfolio-deploy`
2. Smoke-test the live site:
   ```bash
   curl -i https://pavel.stsefanovich.com/api/health       # Expect HTTP 200
   curl -i https://pavel.stsefanovich.com/feed/items.json  # Expect HTTP 404
   ```

---

## 3. Publishing Updates

### Via GitHub Actions (App-CD-Only Manual Human Gate)
- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs automatically on every `pull_request` and `push` to `main` (and supports manual `workflow_dispatch`).
- [`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) is **manual-only** (`workflow_dispatch`) and scoped strictly to **application updates** (no Pulumi CLI, no `iam:*`, no KMS/state access, no DNS/Cognito/SES/API Gateway mutations, and no `portfolio-content` bucket access). All third-party Actions are pinned to verified 40-char `node24` commit SHAs, and Python is pinned to `3.13` via `setup-uv`. Trigger it from **Actions → Deploy Portfolio Application → Run workflow** whenever you want to publish code/content/config updates:
  1. Runs `verify-backend` (Ruff + pytest), `verify-frontend` (tsc + Vitest + Vite build), and `verify-infra` (Ruff + Pulumi mock tests) in parallel with **no `id-token: write`**.
  2. In `jobs.deploy` (`environment: prod`), assumes `AWS_ROLE_ARN` via passwordless GitHub OIDC (`StringEquals` on GitHub's immutable subject `repo:PavelStsefanovich@<owner_id>/portfolio@<repo_id>:environment:prod`).
  3. Reads the 4 non-secret stack outputs from SSM (`/prod/us-east-1/portfolio/{storage/web_bucket_name,cdn/distribution_id,auth/cognito_domain,auth/user_pool_client_id}`).
  4. Builds the ARM64 Lambda bundle, zips `backend/.lambda-build/`, calls `aws lambda update-function-code` on `prod-us-east-1-api-portfolio-fastapi`, and waits via `aws lambda wait function-updated-v2`.
  5. Builds `frontend/dist/` with the SSM-fetched Cognito outputs, syncs assets to `web-assets` S3 (`immutable` assets + `max-age=0` `index.html`), invalidates CloudFront `/*` (ABAC-scoped by `Project=portfolio`, `Environment=prod`), and smoke-tests `/api/health` (`200`) + `/feed/items.json` (`404`).

> **Note:** After a CI Lambda code deploy, the next workstation `make deploy-infra` will show an expected Pulumi diff on the Lambda `code` archive hash and reconcile cleanly back to the local build.

### Infrastructure & Manual Updates from Workstation (`Makefile`)
All supporting AWS infrastructure changes (`infra/`) and teardown (`make destroy`) run **strictly from your workstation** using your local AWS credentials:

| Goal | Command |
| :--- | :--- |
| Full local lint + test + infra + frontend deploy | `make deploy` (or `make deploy YES=1` to skip Pulumi prompt) |
| Frontend-only update (UI / copy / styles) | `make deploy-frontend` |
| Backend / Lambda / Infra-only update | `make deploy-infra` |
| Preview infra diff without applying | `make preview` |
| Run local full-stack dev (`:8000` + `:5173`) | `make dev` |
| Stop stray local dev processes | `make stop-dev` |

---

## 4. Aggregated Portfolio Config Export, Import & Dev/Prod Sync

Profile metadata (`PROFILE`), **Current Craft** (4 items), **Featured Repositories**, and **Field Notes** are stored privately in S3 (`feed/site-config.json`, `feed/items.json`, `/thumbs/*`) in AWS or `.local-data/content/` locally—never in git—and published into the public edge-cached `feed/manifest.json` + `feed/page-N.json`.

Use the unified `Export` / `Import` buttons in Admin Mode (`BentoHeader`) or the `Makefile` targets (backed by [`config_io.py`](../backend/scripts/config_io.py)) to back up, share, or sync everything via one **`portfolio-config.json`** file:

| Command | What It Does |
| :--- | :--- |
| `make seed-notes` | Dev-only: seed the 8 built-in sample Field Notes into local `.local-data/content/` |
| `make export-config` | Export prod S3 aggregated config to `.local-data/backups/portfolio-config.json` |
| `make export-config TARGET=local FILE=my-config.json` | Export local dev aggregated config to a custom JSON file |
| `make import-config FILE=my-config.json` | Import aggregated JSON into prod S3 (`MODE=merge` skips duplicate repos/notes; `MODE=replace` replaces included sections) |
| `make import-config TARGET=local FILE=my-config.json` | Import aggregated JSON into local dev `.local-data/content/` |
| `make sync-config-to-prod` | Push local dev profile, craft, repos, notes & cached thumbnails → prod S3 (`MODE=merge` or `MODE=replace`, single `/feed/*` invalidation) |
| `make sync-config-from-prod` | Pull prod S3 profile, craft, repos, notes & thumbnails → local dev `.local-data/content/` |

### Aggregated JSON Format
`import-config` (and the Admin UI **Import** modal) accepts either a full exported bundle or a subset of sections (`profile`, `craft`, `repos`, `notes`):

```json
{
  "version": 1,
  "kind": "portfolio-config",
  "profile": {
    "name": "Your Name",
    "domain": "example.com",
    "city": "Austin, TX",
    "location": "Austin, TX · Remote (US)",
    "roleLine": "Cloud, DevSecOps & AI Platform Engineer",
    "bio": "Short hero bio...",
    "experienceTagline": "13+ yrs shipping resilient systems",
    "githubUrl": "https://github.com/example",
    "linkedinUrl": "https://www.linkedin.com/in/example"
  },
  "craft": [
    { "tag": "AI", "tone": "sky", "summary": "Bedrock & MCP" },
    { "tag": "IaC", "tone": "indigo", "summary": "OpenTofu & Pulumi" },
    { "tag": "Sec", "tone": "emerald", "summary": "GovCloud & FedRAMP" },
    { "tag": "Ops", "tone": "amber", "summary": "EKS & ARM64 Lambda" }
  ],
  "repos": [],
  "notes": []
}
```

---

## 5. Complete Teardown & Zero-Leftover-Cost Verification

Because the `content` S3 bucket (versioned + `protect=True`) and Cognito User Pool (`deletion_protection=ACTIVE` + `protect=True`) are protected against accidental deletion in `prod`, use **`make destroy`** rather than raw `pulumi destroy`:

1. **(Optional) Export your portfolio config before destroying:**
   ```bash
   make export-config FILE=.local-data/backups/prod-backup.json
   ```
2. **Run safe full teardown:**
   ```bash
   make destroy
   ```
   When prompted, type `destroy-prod`. [`destroy.sh`](../infra/scripts/destroy.sh) automatically:
   - Lifts Cognito `deletion_protection` and Pulumi `protect` / `retain_on_delete` flags (`protectStatefulResources=false`).
   - Empties both `web-assets` and versioned `content` S3 buckets (all object versions and delete markers).
   - Runs `pulumi destroy --yes` to delete CloudFront, Lambda, HTTP API Gateway, SES domain identity, Route 53 records, Cognito User Pool/Domain, S3 buckets, SSM parameters, and all 4 CloudWatch Log Groups.
   - Restores the default `protectStatefulResources` setting in stack config so a future re-deploy is protected again.

3. **Verify zero leftover portfolio resources in AWS (`$0.00/mo`):**
   ```bash
   aws s3api list-buckets --query "Buckets[?contains(Name, '-portfolio-')].Name" --output text
   aws lambda list-functions --region us-east-1 --query "Functions[?contains(FunctionName, 'portfolio')].FunctionName" --output text
   aws logs describe-log-groups --region us-east-1 --query "logGroups[?contains(logGroupName, 'portfolio')].logGroupName" --output text
   aws cognito-idp list-user-pools --region us-east-1 --max-results 20 --query "UserPools[?contains(Name, 'portfolio')].Name" --output text
   aws ssm get-parameters-by-path --region us-east-1 --path "/prod/us-east-1/portfolio" --recursive --query "Parameters[].Name" --output text
   ```
   All five commands should return empty output.

4. **Optional final cleanup:**
   - Remove the empty Pulumi stack state metadata:
     ```bash
     cd ~/workshop/portfolio/infra && env -u VIRTUAL_ENV uv run pulumi stack rm prod
     ```
   - Remove any SES Sandbox verified email identity:
     ```bash
     aws ses delete-identity --region us-east-1 --identity "<your-contact-inbox-email>"
     ```
   - **Shared `cloud-foundation` note:** Route 53 hosted zone (`stsefanovich.com`), wildcard ACM cert (`*.stsefanovich.com`), GitHub OIDC provider/roles, and the shared Pulumi S3 state bucket live in `cloud-foundation` and are shared across projects (e.g., `family.stsefanovich.com`). Only destroy `cloud-foundation` if you are decommissioning the entire AWS account setup.

---

## 6. Troubleshooting

- **`VIRTUAL_ENV=... does not match .venv` warning:** All `Makefile` targets clear `VIRTUAL_ENV` automatically (`env -u VIRTUAL_ENV`). In an interactive shell, run `deactivate` (or `unset VIRTUAL_ENV`) once.
- **`EnvVarNotFoundError` in `cloud-foundation` Terragrunt:** `source .env` alone does not export variables to subprocesses; run `set -a && source .env && set +a` before `terragrunt`.
- **Cognito `Incorrect username or password` / `FORCE_CHANGE_PASSWORD`:** Cognito's pool requires 12+ chars with uppercase, lowercase, and a number. Use `aws cognito-idp admin-set-user-password --permanent` (Step D above) to confirm the user immediately.
- **`Not authorized to perform sts:AssumeRoleWithWebIdentity` in GitHub Actions:** Check whether GitHub enabled immutable OIDC subjects (`use_immutable_subject: true`), which appends `@<owner_id>` and `@<repo_id>` to the JWT `sub` claim. Inspect the exact expected prefix with `gh api repos/<owner>/<repo>/actions/oidc/customization/sub` and ensure the `cloud-foundation` role's `allowed_subjects` matches it verbatim under `StringEquals`.
- **Contact form returns `503` in SES Sandbox:** Confirm `contactRecipientEmail` is verified in AWS SES (`aws ses get-identity-verification-attributes --region us-east-1 --identities "<email>"`) and `stsefanovich.com` shows `Success`.
