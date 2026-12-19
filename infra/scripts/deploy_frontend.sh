#!/usr/bin/env bash
# Build the React/Vite bundle with Pulumi Cognito outputs, sync to S3, and invalidate CloudFront.
set -euo pipefail

ENV_NAME="${1:-prod}"
AWS_REGION="${AWS_REGION:-us-east-1}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INFRA_DIR="${REPO_ROOT}/infra"
FRONTEND_DIR="${REPO_ROOT}/frontend"

unset VIRTUAL_ENV

"${INFRA_DIR}/scripts/pulumi_login.sh" "${ENV_NAME}"

WEB_BUCKET="$(cd "${INFRA_DIR}" && uv run pulumi stack output web_bucket_name)"
DIST_ID="$(cd "${INFRA_DIR}" && uv run pulumi stack output cloudfront_distribution_id)"
COGNITO_DOMAIN="$(cd "${INFRA_DIR}" && uv run pulumi stack output cognito_domain)"
COGNITO_CLIENT_ID="$(cd "${INFRA_DIR}" && uv run pulumi stack output cognito_user_pool_client_id)"
SITE_URL="$(cd "${INFRA_DIR}" && uv run pulumi stack output site_url)"

echo "Building frontend for ${SITE_URL}..."
(
  cd "${FRONTEND_DIR}"
  VITE_API_BASE_URL=/api \
  VITE_COGNITO_DOMAIN="${COGNITO_DOMAIN}" \
  VITE_COGNITO_CLIENT_ID="${COGNITO_CLIENT_ID}" \
  npm run build
)

echo "Syncing frontend/dist to s3://${WEB_BUCKET}/..."
aws s3 sync "${FRONTEND_DIR}/dist" "s3://${WEB_BUCKET}/" \
  --region "${AWS_REGION}" \
  --delete \
  --exclude "index.html" \
  --cache-control "public, max-age=31536000, immutable"

aws s3 cp "${FRONTEND_DIR}/dist/index.html" "s3://${WEB_BUCKET}/index.html" \
  --region "${AWS_REGION}" \
  --cache-control "public, max-age=0, must-revalidate"

echo "Creating CloudFront invalidation (/*) on ${DIST_ID}..."
aws cloudfront create-invalidation \
  --distribution-id "${DIST_ID}" \
  --paths "/*" >/dev/null

echo "Frontend deployed to ${SITE_URL}"
