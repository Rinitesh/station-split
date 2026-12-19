#!/usr/bin/env bash
# Deploys the whole app with AWS SAM. One Lambda serves both the website and the API.
# Usage: BUDGET_EMAIL=you@example.com ./deploy.sh   (BUDGET_EMAIL is optional but recommended)
set -euo pipefail

REGION="${AWS_REGION:-ap-south-1}"
STACK="${STACK_NAME:-station-split}"
BUDGET_EMAIL="${BUDGET_EMAIL:-}"  # optional: gets an email if the bill passes $1
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "==> Running matcher tests"
python3 -m unittest discover -s "$ROOT/backend/tests"

echo "==> Copying website into the Lambda package"
rm -rf "$ROOT/backend/src/static" && mkdir -p "$ROOT/backend/src/static"
cp "$ROOT/frontend/index.html" "$ROOT/frontend/app.js" "$ROOT/frontend/styles.css" "$ROOT/backend/src/static/"

echo "==> Deploying stack '$STACK' to $REGION"
cd "$ROOT/backend"
sam deploy \
  --template-file template.yaml \
  --stack-name "$STACK" \
  --region "$REGION" \
  --capabilities CAPABILITY_IAM \
  --resolve-s3 \
  --no-confirm-changeset \
  --no-fail-on-empty-changeset \
  ${BUDGET_EMAIL:+--parameter-overrides "BudgetEmail=$BUDGET_EMAIL"}

SITE_URL="$(aws cloudformation describe-stacks --stack-name "$STACK" --region "$REGION" \
  --query "Stacks[0].Outputs[?OutputKey=='SiteUrl'].OutputValue" --output text)"

echo
echo "Done. Live app: $SITE_URL"
