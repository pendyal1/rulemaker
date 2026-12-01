#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project=ieor-4570-f26-ap4839
region=us-central1
service=rulemaker
account_args=()
if [[ "${CI:-}" != "true" ]]; then account_args=(--account=ap4839@columbia.edu); fi
# Inspect first. Fail here if credentials or project access are unavailable.
gcloud run services list --project="$project" "${account_args[@]}" --format='table(metadata.name,status.url)'
gcloud artifacts repositories describe rulemaker --location="$region" --project="$project" "${account_args[@]}"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
revision="$(git rev-parse --short HEAD)"
image="$region-docker.pkg.dev/$project/rulemaker/app:$revision"
gcloud builds submit . --tag="$image" --project="$project" "${account_args[@]}"
gcloud run deploy "$service" --image="$image" --project="$project" --region="$region" "${account_args[@]}" \
 --service-account="rulemaker-runtime@$project.iam.gserviceaccount.com" \
 --allow-unauthenticated --min-instances=0 --max-instances=1 --concurrency=8 --cpu=1 --memory=1Gi \
 --timeout=240 --cpu-throttling --set-env-vars="GOOGLE_CLOUD_PROJECT=$project,GOOGLE_CLOUD_LOCATION=global,GEMINI_MODEL=gemini-3.5-flash-lite,RULEMAKER_VERTEX=1" \
 --labels=app=rulemaker
url="$(gcloud run services describe "$service" --project="$project" --region="$region" "${account_args[@]}" --format='value(status.url)')"
python3 scripts/smoke.py "$url" --require-vertex
printf '\nRulemaker verified: %s\n' "$url"
