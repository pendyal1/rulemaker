# Validation record

Date: November 30, 2026 (US Eastern).

## Completed in the implementation environment

- 24 Python unittest tests passed in about 1.3 seconds.
- Three full original/revision/sensitivity scenarios generated successfully.
- Nine nominal team optima matched an independent dynamic-programming solver to within 0.00011 seconds (the exported utility is rounded to 0.0001 seconds).
- JavaScript syntax and deployment shell syntax checks passed.
- Historical OpenF1 race, lap, stint and pit endpoints were read directly in the browser. Cache covers 170 lap records and six pit records.

The independent solver uses state `(race lap, stint count, compound bitmask)` and sums individual laps. It does not call the production enumerator, integrated stint timing, or optimization function. Additional random plans compare analytical integrated timing with a separate per-lap clock.

## Coverage

Schema: unknown fields, missing fields, boolean/fractional counts, unsupported compounds, duplicate compounds, impossible stop/compound combinations, invalid pit windows, minimum stint bounds, first/last stint feasibility, contradictory windows, unsupported natural-language clauses, and invalid model outputs.

Simulation: exact candidate count, legality enforcement, all-compound legal enumeration, independent optimum checking, deterministic replay, pit-loss linearity, degradation monotonicity, operational metric calculation, and critic evidence checks.

HTTP: health, interpretation tokens bound to immutable context, explicit original/revision approval requirements, revision-hash tamper rejection, foreign-origin rejection, path traversal rejection, missing/expired jobs, unsupported objectives and contradictory rules. These handlers initially ran against in-memory streams because the local sandbox denied socket binding.

Browser suite: five Playwright tests exercise the real HTTP server, full rule entry/interpretation/approval/search/revision/comparison, all-compound and one-stop scenarios, contradictory input, stale interpretation invalidation, linked lap inspection, baseline view, evidence download, script-like unsupported text, mobile overflow, labels and keyboard skip navigation. Screenshots and JSON reports are uploaded as the `rulemaker-browser-evidence` workflow artifact. Test results are authoritative only after the workflow completes.

## Completed in isolated CI

[Validation run 46560841029](https://github.com/pendyal1/rulemaker/actions/runs/46560841029) passed all 24 Python tests, all three scenarios/nine DP checks, SDK configuration construction with google-genai 2.34.0, five Chromium browser tests, and the full HTTP smoke cycle. Browser tests took 31.3 seconds. Four screenshots were generated and committed by the passing workflow. No Gemini network call was made; cloud credentials are intentionally absent from this validation workflow.

Screenshots were visually reviewed for the editor/workbench, strategy cards and comparison. A subsequent review fix keeps the active rule summary aligned with the selected original/baseline/revision view.

## Initial expected nominal properties

| Scenario | Independently checked property |
|---|---|
| Two-stop mandate | Baseline already selects two stops for all agents; plans and metrics unchanged; diversity 2.339% |
| All three compounds | Every plan uses S/M/H; minimum selected stint 13 laps; approved minimum-stint-15 revision achieves 15 laps |
| One-stop window | Exactly one stop in laps 20–40; every stint at least 10 laps; finish spread 113.121 s |
| Contradictory window | Two stops within laps 20–25 with 10-lap minimum stints rejected before search |

## Not yet verified in the initial environment

Google OAuth and GCP endpoints could not be resolved from the execution shell, so project inventory, Cloud Build, Cloud Run deployment, live Vertex invocation, public URL and public health checks were not completed. No claims are made about unavailable IAM permissions or actual cloud model access. The browser also disallows local file URLs; the portable review was not used to bypass that restriction.

`python scripts/smoke.py PUBLIC_URL --require-vertex` must pass after deployment. It explicitly requires a successful Vertex interpreter, all three Gemini proposals simulated legally, Gemini critic ranking and revision selection, health, original approval, complete search, explicit revision approval and final comparison.
