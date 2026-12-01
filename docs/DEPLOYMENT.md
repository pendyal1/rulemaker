# Deploying Rulemaker

Target: project `ieor-4570-f26-ap4839`, service `rulemaker`, region `us-central1`. Use the existing `ap4839@columbia.edu` account. Do not change project billing, sibling services or their source repositories.

## One-time setup and deployment

Run from this repository in an environment with outbound Google access and the existing gcloud credentials:

```bash
gcloud auth list
gcloud run services list --project=ieor-4570-f26-ap4839 --account=ap4839@columbia.edu
bash scripts/bootstrap_gcp.sh
bash scripts/deploy.sh
```

If authentication actually needs refreshing, use `gcloud auth login ap4839@columbia.edu`; the original session's error was a DNS/network failure, not proof that the credentials were invalid.

Bootstrap creates a dedicated Artifact Registry Docker repository `rulemaker` and runtime service account `rulemaker-runtime`. It grants that account `roles/aiplatform.user` in the named project. APIs: Cloud Run, Cloud Build, Artifact Registry, Vertex AI and IAM. It does not configure billing. Inspect enabled APIs first; enabling a project API is shared infrastructure but does not edit a sibling service.

The deployment identity must be able to submit builds, write Rulemaker images, deploy this service, set its public invoker policy and act as the runtime identity. The Cloud Build execution account must be permitted to push to Rulemaker's artifact repository. Existing project IAM has not been verified because network access was unavailable; the script fails on missing access rather than silently broadening unrelated permissions.

The container runs as UID 10001. Its only external runtime dependency is Vertex AI. No user key is baked into the image. The production service is public and intentionally bounds inference and simulation requests.

## GitHub Actions with short-lived identity

The `Deploy Rulemaker to Cloud Run` workflow is manual (`workflow_dispatch`) and uses `google-github-actions/auth`, OIDC and Workload Identity Federation. It never needs a downloadable service-account key.

Set these **repository variables**, after creating an identity provider restricted to the exact repository and main branch:

| Variable | Value |
|---|---|
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/rulemaker/providers/github` |
| `GCP_DEPLOY_SERVICE_ACCOUNT` | A dedicated deployer service-account email in `ieor-4570-f26-ap4839` |

An administrator should configure the provider's issuer as `https://token.actions.githubusercontent.com`, map `google.subject=assertion.sub`, and restrict its attribute condition to the repository's immutable numeric owner/repository IDs and `assertion.ref == 'refs/heads/main'`. Bind only the exact repository subject to `roles/iam.workloadIdentityUser` on the deployer. The repository IDs are available from GitHub's repository API; the project number is available from `gcloud projects describe`.

Scope the deployer's Run permissions to the existing `rulemaker` service after the initial account-driven deployment; grant artifact write only on the `rulemaker` repository and `iam.serviceAccountUser` only on `rulemaker-runtime`. Build submission permissions and the builder's repository permissions are also required. Avoid reusing a sibling application's identity. The deployment script's public invoker setting additionally requires `run.services.setIamPolicy` on this service.

After repository variables and identity are configured, open Actions, select the deployment workflow and run it from `main`. It runs the Python tests, builds a tagged image, deploys, and verifies a full public design cycle with live Vertex required. A model or permission failure fails verification instead of claiming a working deployment.

## Runtime controls

- Minimum instances 0; maximum 1; one vCPU; 1 GiB memory; concurrency 8; request timeout 240 seconds.
- At most two in-process experiments, three team workers each.
- Up to 42,087 legal candidates per team; 5 one-field revisions; 6 one-at-a-time sensitivity perturbations.
- Up to 6 Gemini calls per uncached design cycle; 1,600 output tokens per call; 25-second call timeout; one attempt.
- One-hour result and approval expiry; bounded caches; no persistent database.
- JSON input at most 8,192 bytes; prompt at most 1,000 characters; same-origin writes and CSP.
- Hourly per-instance quotas; instance replacement resets quotas and caches. These controls bound individual work, not total account spend.

The long-poll job endpoint holds a request open while a computation is in progress, so request-based CPU allocation can support the background worker. With only one instance, session state is normally colocated; a restart still discards state. A durable multi-instance deployment would need shared job storage and globally coordinated quotas.

## Verify independently

```bash
url=$(gcloud run services describe rulemaker \
  --project=ieor-4570-f26-ap4839 --region=us-central1 \
  --account=ap4839@columbia.edu --format='value(status.url)')
curl --fail "$url/health"
python3 scripts/smoke.py "$url" --require-vertex
```

The manual deployment workflow also runs all five browser tests against the public service and uploads their evidence. To run those separately:

```bash
npm ci
npx playwright install chromium
RULEMAKER_BASE_URL="$url" npm run test:browser
```

When `RULEMAKER_BASE_URL` is set, no local web server is launched. The ordinary validation workflow tests a local server in its isolated runner; that establishes application behavior but does not establish Cloud Run ingress, latency, IAM or Vertex availability.

## Cost estimate

Global Gemini 3.5 Flash-Lite: published $0.30 per million input tokens and $2.50 per million output tokens, checked November 30, 2026 US Eastern. A short uncached cycle is roughly $0.005–$0.03 including small compute time, before free-tier discounts. This is not a measured bill. Cloud Build, Artifact Registry storage, log storage, network egress and model reasoning/output vary. Zero minimum instances removes idle provisioned compute; application quotas are not billing limits.

References: https://cloud.google.com/model-garden/pricing and https://cloud.google.com/run/pricing.
