# Rulemaker

**Write the rule. Find the edge.**

Rulemaker is an interactive F1 sporting-rule laboratory. Propose a tyre or pit-stop rule, approve its interpretation, and let three agents search every legal strategy. Inspect the resulting incentives, change the assumptions, and approve a constrained revision before comparing it with your original rule and a hypothetical baseline.

[Repository](https://github.com/pendyal1/rulemaker) · [Portable three-scenario review](docs/rulemaker-review.html) · [Validation details](docs/VALIDATION.md) · [Deployment](docs/DEPLOYMENT.md)

**Deployment status:** Cloud Run deployment and Vertex live verification are pending network access. The implementation session could not resolve Google endpoints or bind a local server. No production URL is claimed. GitHub Actions runs the HTTP application and browser suite in an isolated runner; consult its actual status for the latest results.

## The workshop

![Rule editor and strategy workbench](docs/workshop.png)

![Searched strategies and linked race visualization](docs/strategy-search.png)

Screenshots above come from a passing Chromium browser run of the real HTTP application in deterministic mode. They are not production/Vertex screenshots.

The interface combines a rule editor, explicit interpretation approval, independently optimized team cards, an interactive lap inspector, linked stint and gap charts, computed incentive evidence, six sensitivity perturbations, a revision desk, and a three-way comparison. Downloadable JSON includes the experiment, calibration, source provenance and any approved revision.

This prototype supports one verified historical calibration: **Bahrain 2024, OpenF1 session 9472**. Every rule, including the baseline, is hypothetical. It is not a complete recreation of that race or an FIA compliance tool.

## What is searched

| Parameter | Supported domain |
|---|---|
| Stops | Minimum and maximum from 0 to 2 |
| Dry compounds | S, M, H; required named compounds and/or 1–3 distinct compounds |
| Pit window | One inclusive pit-in lap interval within 1–56 |
| Minimum stint | 1–57 laps, including the first and final stint |
| Strategy choices | Every integer pit-in lap combination and every compound sequence |

Zero-stop plans are available when compound constraints allow them. Repeated compounds are legal. Every set starts fresh. There are no tyre inventory limits. There are at most **42,087 candidates per team**, at one-lap resolution; no candidate sampling is used.

Unsupported requests, including DRS, points, wet tyres, safety-car conditions and penalties, are rejected. Contradictory rules are rejected before search. The deterministic offline interpreter intentionally accepts only the documented examples and an anchored grammar; varied natural language uses Gemini when enabled.

## Agents and architecture

```mermaid
flowchart TD
    User["Rule and objective"] --> Interpreter["Gemini interpreter and schema validation"]
    Interpreter --> Approval["Human interpretation approval"]
    Approval --> Teams["Three independent team agents"]
    Teams --> Tools["Legality, timing, exhaustive search tools"]
    Tools --> Critic["Critic and sensitivity checks"]
    Critic --> Revision["Constrained revision screening"]
    Revision --> Human["Human revision approval"]
    Human --> Comparison["Baseline / original / revision"]
```

The Python HTTP application serves plain HTML, CSS and JavaScript. Simulation and deterministic examples require no third-party Python packages. The optional cloud integration uses the official **Google Gen AI SDK 2.34.0**, `vertexai=True`, Application Default Credentials, the `global` endpoint, and configurable model `gemini-3.5-flash-lite`. No external AI API, database or paid data service is required.

| Agent | Circumstances and objective | Tool-backed behavior |
|---|---|---|
| Interpreter | User's supported sporting-rule request | Produces structured JSON; strict application validation and exact feasibility check |
| Apex | Front-runner; pace offset 0 s/lap; wear 0.90× | Proposes a plan, simulates it if legal, then exhaustively minimizes nominal race time |
| Vector | Midfield; +0.95 s/lap; wear 1.10× | Minimizes the stress clock at 1.20× chosen degradation and +3 s per stop |
| Wildcard | Underdog; +1.85 s/lap; wear 1.00× | Minimizes nominal time plus a 2 s utility penalty per stop within two laps of fixed rival pits |
| Critic | Audit the incentives against the chosen objective | Verifies legality; derives short-stint, clustering and diversity findings; Gemini ranks existing evidence IDs |
| Revision agent | Only valid, single-field changes | Screens at most five candidates; Gemini selects among tied best measured choices |

The three team agents execute in a `ThreadPoolExecutor` with three workers. Gemini proposals are bounded, rejected if illegal, and individually simulated before the exhaustive verifier chooses the final plan. The simulator determines every reported outcome. The critic cannot introduce an unsupported numerical claim, and the revision agent cannot invent fields or parameters.

If Vertex is unavailable, deterministic optimization continues and the actual mode is recorded per agent. No offline result is presented as a Gemini result. At most six Gemini calls are made per uncached design cycle: interpretation, three team proposals, evidence ranking, and revision selection. Revised-rule comparison uses deterministic searches.

**These are fixed-condition optima, not equilibria.** Wildcard compares its pit timing with the frozen historical pit laps 13, 17, 33 and 37. Rivals do not respond. There is no strategic-response iteration, game-theoretic payoff matrix or equilibrium check. A selected optimum need not be unique; alternatives and the next-best utility gap are exposed.

## Model and provenance

The cached projection in [`data/bahrain-2024.json`](data/bahrain-2024.json) contains 170 lap times, nine stints and six pit records for drivers 1, 4 and 31. Endpoints were directly checked, and source URLs and retrieval date are recorded in the file. Driver 31 completed 56 laps; the hypothetical simulation runs all agents for 57 laps. The modeled teams are synthetic circumstances, not replicas of those drivers.

To re-fetch the same projection, run `python3 scripts/refresh_data.py` in a network-enabled environment and then rerun validation. `data/SHA256SUMS` fingerprints the checked cache.

Source: [OpenF1 historical API documentation](https://openf1.org/docs/). Historical data is freely accessible. OpenF1 is unofficial and independent of Formula 1. Timing data is attributed to OpenF1; the software license does not assert ownership or relicensing of upstream race data.

Each lap is computed as:

`base + team offset + fuel trend × race lap + compound pace + compound degradation × team wear × degradation multiplier × tyre age + pit loss if stopping`

| Component | Value or method |
|---|---|
| Base lap | 95.820954 s, corrected driver-1 hard-tyre sample median |
| Fuel trend | −0.045 s/race lap, an explicit assumption |
| Net pit loss | 24.315 s, median excess time of the in/out pair against adjacent clean reference laps |
| Soft / hard wear | 0.088947 / 0.104238 s per lap of tyre age, robust within-stint slope estimates |
| Soft fresh pace relative to hard | +0.747582 s/lap, descriptive sample residual estimate |
| Medium fresh pace relative to hard | +1.173791 s/lap: midpoint(S,H) + 0.8 s/lap, assumed |
| Medium wear | 0.096592 s per lap-age: assumed midpoint(S,H) |

Pit-lane durations are retained as evidence and **are not substituted for net time loss**. Calibration removes first-race laps, pit-in/out laps and initial stint laps, then uses robust within-stint slopes with an assumed fuel correction. Full methods and intermediate samples are exposed through `/api/config`.

The unusual fitted soft-versus-hard ordering reflects this small, managed-race sample. It is not a causal tyre-performance estimate and must not be generalized. Medium tyres are not observed in the retained sample. A ±1 s/lap medium-pace sensitivity explicitly probes this assumption.

### Objectives are operational proxies

- **Strategy diversity:** for each of three team pairs, divide the number of race laps on different compounds by 57; average the three fractions and multiply by 100. This measures compound-schedule disagreement, not every kind of strategic variety.
- **Closer finishes:** minimize the range of the three nominal total times. This measures neither overtaking nor processional racing directly.
- **Meaningful compound use:** maximize the shortest selected stint across all three teams. The critic separately flags stints of two laps or fewer.

Entertainment and fairness are not claimed as objective truths. The user chooses the proxy. Revisions can tie or worsen a proxy; the interface reports this and does not manufacture an improvement.

Sensitivity varies degradation by ±25%, net pit loss by ±3 s, and medium pace by ±1 s/lap, one at a time. All teams re-optimize under every perturbation. Once approved, the revision is also re-optimized under all six perturbations.

## Three exact demos

Use the default assumptions for each walkthrough.

### 1. Does requiring two stops create more variety?

1. Choose **Greater strategy diversity**.
2. Enter exactly: `Require two pit stops to encourage strategic variety.`
3. Interpret; check exactly two stops, at least two distinct compounds, full pit window and minimum stint one.
4. Approve and run. Inspect team cards and the evidence audit.
5. Approve the proposed revision and inspect the comparison and sensitivity table.

Expected nominal property: baseline already selects two stops for every agent. The mandate changes neither plan nor metric. Compound disagreement is **2.339%**, and pit timing clusters around laps 20–21 and 40–42. The tested revision is a tie on the chosen proxy and is labeled accordingly.

### 2. Does all-compound use need a minimum duration?

1. Click **Three compounds. Meaningful use?** or choose **More meaningful compound use**.
2. Enter exactly: `Require two stops and all three compounds.`
3. Interpret and approve; inspect the compound blocks and shortest stint.
4. Approve the proposed minimum-stint revision.

Expected nominal property: all three compounds are used. The original shortest selected stint is **13 laps**, not a token stint; the system makes no token-stint finding. The constrained revision raises the minimum to 15, and the shortest selected stint becomes **15 laps**. Original diversity is **35.673%**, revised **38.012%**. These are modeled results, not predictions about actual teams.

### 3. Does a one-stop pit window close the field?

1. Click **Can a window close the gap?** or choose **Closer modeled finishes**.
2. Enter exactly: `Require one stop between laps 20 and 40 with a minimum stint of 10 laps.`
3. Interpret and approve. Verify all selected pit laps are inside the window and every stint is at least ten laps.
4. Inspect who benefits, approve the proposed revision, and compare all three clocks.

Expected nominal property: Apex pits at lap 31, Vector at 29, Wildcard at 30. Finish spread is **113.121 s** versus baseline **110.759 s**; this rule does not improve the chosen proxy in this nominal setup. The best screened one-field revision is a tie.

For an infeasibility demonstration, enter `Require two stops between laps 20 and 25 with a minimum stint of 10 laps.` The two stops cannot be separated by ten laps; interpretation rejects the rule before any team search.

Each demo's three team utility optima is independently checked by a dynamic-programming solver that never calls the production enumerator, integrated timing table or search function. Generated records and checks are in [`tests/fixtures/scenarios.json`](tests/fixtures/scenarios.json).

## Run locally

Python 3.9+ runs the deterministic application. Python 3.11+ is recommended for the cloud SDK; the production container uses 3.13.

```bash
python3 -m app.server
# http://localhost:8080
```

For Gemini through Vertex AI:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
gcloud auth application-default login --account=ap4839@columbia.edu
export GOOGLE_CLOUD_PROJECT=ieor-4570-f26-ap4839
export GOOGLE_CLOUD_LOCATION=global
export RULEMAKER_VERTEX=1
export GEMINI_MODEL=gemini-3.5-flash-lite
python -m app.server
```

The identity needs Vertex AI invocation permission. Cloud Run uses a dedicated runtime service account and no API key. Never commit credentials or the ignored `.local` directory.

## Validate

```bash
python3 -m unittest discover -s tests -v
python3 scripts/scenarios.py
node --check static/app.js
npm install
npx playwright install chromium
npm run test:browser
python3 scripts/smoke.py http://localhost:8080
```

**24 unit tests, five browser tests, nine independent optimum checks, and the full HTTP design-cycle smoke test passed.** [Passing CI run](https://github.com/pendyal1/rulemaker/actions/runs/46560841029). Browser coverage includes both approval stages, the complete comparison, all three scenarios, invalid rules, evidence download and a 390 px mobile layout. These checks use deterministic agents; live Vertex and public Cloud Run verification remain pending. See [the validation record](docs/VALIDATION.md) for precise coverage and current limits.

## Deployment and cost controls

The separate target is Cloud Run service **`rulemaker`**, project **`ieor-4570-f26-ap4839`**, region **`us-central1`**. [`scripts/bootstrap_gcp.sh`](scripts/bootstrap_gcp.sh) inspects existing services, creates only Rulemaker's artifact repository and runtime identity, and enables required APIs. [`scripts/deploy.sh`](scripts/deploy.sh) tests, builds, deploys and verifies a complete public rule-design cycle with live Vertex required.

Scale settings: zero minimum instances, one maximum instance, one vCPU, 1 GiB RAM, concurrency eight, 240-second request timeout. At most two experiments execute concurrently. Long-poll job requests keep an active request while searches run, permitting request-based CPU billing. In-memory jobs, results and approval tokens expire after one hour and can disappear on instance restart; this is a stateless portfolio deployment, not durable experiment storage.

The application bounds input size, candidate counts, model output tokens, provider timeout, model retries, team workers, revision candidates and sensitivity rounds. Identical model requests and experiments are cached. There is an hourly per-instance/connection-address quota; it is not a global billing cap and can reset when the instance restarts. Rate limiting may be shared by visitors behind Cloud Run's proxy.

At current published global Gemini 3.5 Flash-Lite rates ($0.30/M input, $2.50/M output tokens), a small uncached cycle is approximately **$0.005–$0.03**, including modest Cloud Run compute, before free tier. This is an estimate, not a measured bill. Retries are limited to one attempt. Artifact storage, builds, logs and egress are additional; paid activity stays within GCP. Idle compute scales to zero. [Vertex pricing](https://cloud.google.com/model-garden/pricing) · [Cloud Run pricing](https://cloud.google.com/run/pricing).

The manual GitHub Actions deployment workflow uses Workload Identity Federation, never a service-account key. It requires project-specific identity setup and two repository variables; see [deployment instructions](docs/DEPLOYMENT.md). No sibling service or billing setting is changed by the scripts.

## Limits that matter

This is an additive free-air model with linear age cost and a small confounded calibration. It omits traffic, passing, rain, safety cars, red flags, tyre warm-up, limited sets, used tyres, double stacking, failures and rival responses. It extrapolates beyond observed stint lengths. Tie-breaking can change measured diversity, so near-optimal alternatives and exact strategy changes are exposed. Six one-at-a-time sensitivities do not cover joint uncertainty.

The revision menu is a bounded set of up to five single-field changes. It is not a global search over possible sporting regulations. No result establishes an equilibrium, fairness, entertainment value, real-world causal effect, full FIA legality or an authoritative regulatory assessment.

## Official implementation references

Verified November 30, 2026 (US Eastern): [Google Gen AI SDK](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/sdks/overview), [structured output](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/control-generated-output), [model lifecycle](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions), [official Python SDK](https://github.com/googleapis/python-genai), and [Playwright web-server configuration](https://playwright.dev/docs/test-webserver). The model is configurable and must pass the live smoke test in the target project before deployment is declared verified.

## License

Application code: MIT. Historical timing records remain attributed to their upstream source; no affiliation with Formula 1 or FIA is implied.
