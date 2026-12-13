# BRACE v61 — Pinned CI Job and Step Failure Diagnostics

## Purpose
The predecessor BRACE v60 gate checks an exact caller-pinned historical GitHub Actions inventory. v61 performs deeper read-only diagnostics of each pinned run's jobs and steps. The target is to distinguish a genuinely completed software qualification from a run that is queued, cancelled, partial, truncated, or contradicts its job outcomes.

## Implementation
`brace-ci-diagnostics-v61.mjs` reads the official GitHub Actions run and associated `/jobs?per_page=100` endpoint for every independently pinned run ID, SHA, and workflow path. It checks identity, repository, status/conclusion consistency, job run IDs, nonduplicated job IDs, and full job enumeration. An incomplete inventory is rejected rather than trusted. All returned steps are included for diagnosis.

A failed or cancelled run or job yields `STOP_CI_FAILURES`. Unfinished work or missing jobs yields `HOLD_INCOMPLETE_CI`. Complete successful jobs yield `SOFTWARE_JOBS_SCREENED_FINALITY_HOLD`, which refers to software evidence alone. Contradictory success claims fail closed.

## Qualification
- v61 source and 15 adversarial test cases are committed.
- v61 CI Node 22/24 must run before source-test PASS is claimed.
- Historical v43–v60 actions remain individually unqualified until their original job outcomes are checked against independent pins.
- Real custodian identity, off-host retention, and physical recovery: UNVERIFIED.
- External finality: HOLD.

## Operational diagnostic steps
1. Independently retain the intended commit and workflow path for each required run.
2. Check that the run completed successfully and returned every job and step.
3. For a genuine failure, examine the failed job logs and exact file/line before advancing. Never count a later queued rerun as an automatic repair.
4. If an API response is incomplete or pagination is required, HOLD and fetch a complete inventory; never assume a truncated list contains all evidence.
5. Require real independently retained custody and cold-start evidence before separately assessing external finality.

## Next boundary
BRACE v62 should reconcile actual historical CI failures and source-level test defects; physical-custody qualification must remain a separate externally administered process.

**Hegemonic. Diodic. Temporal.**
