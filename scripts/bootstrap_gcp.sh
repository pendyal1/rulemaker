#!/usr/bin/env bash
# One-time isolated resources. No billing configuration or sibling service is changed.
set -euo pipefail
project=ieor-4570-f26-ap4839
account=ap4839@columbia.edu
region=us-central1
gcloud run services list --project="$project" --account="$account" --format='table(metadata.name,status.url)'
gcloud services list --enabled --project="$project" --account="$account" --format='value(config.name)'
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com aiplatform.googleapis.com iam.googleapis.com --project="$project" --account="$account"
if ! gcloud artifacts repositories describe rulemaker --location="$region" --project="$project" --account="$account" >/dev/null; then
 gcloud artifacts repositories create rulemaker --repository-format=docker --location="$region" --project="$project" --account="$account" --description='Rulemaker images only'
fi
if ! gcloud iam service-accounts describe "rulemaker-runtime@$project.iam.gserviceaccount.com" --project="$project" --account="$account" >/dev/null; then
 gcloud iam service-accounts create rulemaker-runtime --display-name='Rulemaker Vertex runtime' --project="$project" --account="$account"
fi
gcloud projects add-iam-policy-binding "$project" --member="serviceAccount:rulemaker-runtime@$project.iam.gserviceaccount.com" --role=roles/aiplatform.user --condition=None --account="$account"
