# BRACE v60 — Historical CI Qualification Admission

## Why this is needed
BRACE v43–v59 repeatedly accumulated queued GitHub Actions workflows and Pages deployments. Source commits and test declarations were not equivalent to executed CI qualification. v60 supplies an independent caller-pin based workflow-admission gate before any "PASS" statement is promoted.

## Executable gate
`brace-ci-admission-v60.mjs` checks exactly seventeen pinned workflow runs (v43–v59), each bound to an expected workflow path, repository, run ID, and caller-retained commit SHA. The gate fetches the official GitHub Actions API over HTTPS, refuses unknown run states, mismatched workflow identities, incorrect repository or head SHA, duplicate run IDs, and inadmissible events. It distinguishes:
- `HOLD_CI_PREREQUISITES_PENDING` for any queued, pending, in-progress, requested or waiting run.
- `STOP_FAILED_CI_PREREQUISITES` for any failure, cancellation, skipped, timed-out, action-required or other unsuccessful conclusion, even if other prerequisites are queued.
- `CI_PREREQUISITES_SCREENED_FINALITY_HOLD` only when all seventeen runs have completed with success **and** exactly match the caller's independently held immutable pins.
- `HOLD_NO_EXTERNAL_RUN_PINS` when no pinned inventory was submitted.

The fourteen authored adversarial tests use explicitly opted-in synthetic transports. They do not count as actual historical workflow success.

## Evidence still missing
- Actual completed success results for all historical v43–v59 workflows: PENDING.
- This v60 gate's own Node 22/24 CI execution: PENDING.
- Latest GitHub Pages deployment: verify independently.
- Independent legal custodian/operator control: UNVERIFIED.
- Off-host retention and physical cold recovery: UNVERIFIED.
- External finality: HOLD.

## Operator usage
Use `auditHistoricalCiV60({callerPinnedRuns})` with the seventeen keys `"43"` through `"59"`, each holding `{"runId": <integer>, "headSha": "<40-character Git SHA>"}`. Pins must be retained out of band before trusting the returned run details. Do not use a run ID discovered solely from the same candidate result as its own independent trust pin.

When a failure is seen, STOP and investigate that specific workflow job before promoting any dependent qualification. The repo source is allowed to evolve while software qualification remains clearly on HOLD.

## Next meaningful boundary
BRACE v61: audit workflow failure diagnostics and require verified original non-synthetic custodian evidence. Do not invent success from queue membership.

**Hegemonic. Diodic. Temporal.**
