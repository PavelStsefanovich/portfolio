#!/usr/bin/env bash
# Safely tear down all portfolio AWS resources (lifting protection, emptying S3, destroying stack).
set -euo pipefail

ENV_NAME="${1:-prod}"
AWS_REGION="${AWS_REGION:-us-east-1}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INFRA_DIR="${REPO_ROOT}/infra"
BACKEND_DIR="${REPO_ROOT}/backend"

unset VIRTUAL_ENV

"${INFRA_DIR}/scripts/pulumi_login.sh" "${ENV_NAME}"

WEB_BUCKET="$(cd "${INFRA_DIR}" && uv run pulumi stack output web_bucket_name 2>/dev/null || true)"
CONTENT_BUCKET="$(cd "${INFRA_DIR}" && uv run pulumi stack output content_bucket_name 2>/dev/null || true)"
USER_POOL_ID="$(cd "${INFRA_DIR}" && uv run pulumi stack output cognito_user_pool_id 2>/dev/null || true)"
DIST_ID="$(cd "${INFRA_DIR}" && uv run pulumi stack output cloudfront_distribution_id 2>/dev/null || true)"

echo "========================================================================"
echo "WARNING: This will PERMANENTLY DESTROY all portfolio resources in '${ENV_NAME}':"
echo "  - CloudFront distribution : ${DIST_ID:-<none>}"
echo "  - S3 web bucket           : ${WEB_BUCKET:-<none>}"
echo "  - S3 content bucket       : ${CONTENT_BUCKET:-<none>} (all Field Notes & thumbnails)"
echo "  - Cognito user pool       : ${USER_POOL_ID:-<none>}"
echo "  - Lambda, HTTP API Gateway, SES domain identity, Route 53 records, LogGroups"
echo "========================================================================"

if [[ "${FORCE_DESTROY:-0}" != "1" ]]; then
  read -r -p "Type 'destroy-${ENV_NAME}' to confirm permanent destruction: " CONFIRM
  if [[ "${CONFIRM}" != "destroy-${ENV_NAME}" ]]; then
    echo "Aborted. Nothing was destroyed."
    exit 1
  fi
fi

# Ensure Lambda build directory exists so Pulumi program evaluates cleanly during `up` / `destroy`.
if [[ ! -d "${BACKEND_DIR}/.lambda-build" ]]; then
  echo "Building temporary Lambda archive so Pulumi can evaluate the stack..."
  (cd "${BACKEND_DIR}" && uv run python scripts/build_lambda.py)
fi

cd "${INFRA_DIR}"

echo "[1/4] Lifting Cognito deletion protection & Pulumi protect flags..."
uv run pulumi config set protectStatefulResources false
uv run pulumi up --yes --non-interactive

echo "[2/4] Emptying S3 buckets (including all object versions & delete markers)..."
for bucket in "${WEB_BUCKET}" "${CONTENT_BUCKET}"; do
  if [[ -z "${bucket}" ]]; then
    continue
  fi
  echo "  Emptying s3://${bucket}..."
  (cd "${BACKEND_DIR}" && uv run python - "${bucket}" "${AWS_REGION}" <<'PY'
import sys
import boto3
from botocore.exceptions import ClientError

bucket, region = sys.argv[1], sys.argv[2]
s3 = boto3.client("s3", region_name=region)

try:
    s3.head_bucket(Bucket=bucket)
except ClientError as exc:
    code = exc.response.get("Error", {}).get("Code", "")
    if code in ("404", "NoSuchBucket"):
        print(f"  Bucket {bucket} does not exist; skipping.")
        sys.exit(0)
    raise

paginator = s3.get_paginator("list_object_versions")
deleted = 0
for page in paginator.paginate(Bucket=bucket):
    batch = [
        {"Key": obj["Key"], "VersionId": obj["VersionId"]}
        for obj in page.get("Versions", []) + page.get("DeleteMarkers", [])
    ]
    for i in range(0, len(batch), 1000):
        chunk = batch[i : i + 1000]
        s3.delete_objects(Bucket=bucket, Delete={"Objects": chunk, "Quiet": True})
        deleted += len(chunk)

# Also catch any non-versioned objects just in case.
obj_paginator = s3.get_paginator("list_objects_v2")
for page in obj_paginator.paginate(Bucket=bucket):
    batch = [{"Key": obj["Key"]} for obj in page.get("Contents", [])]
    for i in range(0, len(batch), 1000):
        chunk = batch[i : i + 1000]
        s3.delete_objects(Bucket=bucket, Delete={"Objects": chunk, "Quiet": True})
        deleted += len(chunk)

print(f"  Deleted {deleted} object/version entries from s3://{bucket}")
PY
)
done

echo "[3/4] Destroying Pulumi stack '${ENV_NAME}'..."
uv run pulumi destroy --yes --non-interactive

echo "[4/4] Restoring default protectStatefulResources stack setting..."
uv run pulumi config rm protectStatefulResources >/dev/null 2>&1 || true

echo ""
echo "Checking for any leftover portfolio resources in ${AWS_REGION}..."
aws s3api list-buckets --query "Buckets[?contains(Name, '-${ENV_NAME}-portfolio-')].Name" --output text || true
aws lambda list-functions --region "${AWS_REGION}" --query "Functions[?contains(FunctionName, '${ENV_NAME}-${AWS_REGION}-api-portfolio')].FunctionName" --output text || true
aws logs describe-log-groups --region "${AWS_REGION}" --query "logGroups[?contains(logGroupName, 'portfolio')].logGroupName" --output text || true

echo ""
echo "Destroy complete! Optional final cleanup notes:"
echo "  - To remove stack state metadata completely: cd infra && uv run pulumi stack rm ${ENV_NAME}"
echo "  - To remove a Sandbox-verified recipient email in SES: aws ses delete-identity --region ${AWS_REGION} --identity <email>"
echo "  - Foundational DNS/ACM/OIDC resources remain managed by cloud-foundation."
