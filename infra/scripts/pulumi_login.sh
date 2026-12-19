#!/usr/bin/env bash
# Log into the shared S3 Pulumi state backend from cloud-foundation SSM and select a stack.
set -euo pipefail

ENV_NAME="${1:-prod}"
AWS_REGION="${AWS_REGION:-us-east-1}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
INFRA_DIR="${REPO_ROOT}/infra"

unset VIRTUAL_ENV

BUCKET="$(aws ssm get-parameter \
  --region "${AWS_REGION}" \
  --name "/global/us-east-1/cloud-foundation/pulumi-state/bucket_name" \
  --query "Parameter.Value" \
  --output text)"

if [[ -z "${BUCKET}" || "${BUCKET}" == "None" ]]; then
  echo "Error: failed to resolve Pulumi state bucket from SSM." >&2
  exit 1
fi

cd "${INFRA_DIR}"
pulumi login "s3://${BUCKET}/portfolio" >/dev/null

if ! uv run pulumi stack select "${ENV_NAME}" >/dev/null 2>&1; then
  echo "Error: Pulumi stack '${ENV_NAME}' does not exist yet." >&2
  echo "Initialize it once (see docs/operations.md):" >&2
  echo "  cd infra && uv run pulumi stack init ${ENV_NAME} --secrets-provider=\"awskms://alias/global-us-east-1-pulumi-state?region=${AWS_REGION}\"" >&2
  exit 1
fi

echo "Logged into s3://${BUCKET}/portfolio (stack: ${ENV_NAME})"
