# BRACE v73 — Dual CI Job V8 Module Observation and Receipt Reconciliation

## Predecessor established
BRACE v72 GitHub Actions run 49121038676 completed SUCCESS, observing four real Node test subprocesses, fifteen adversarial tests and a canonical receipt digest. GitHub Pages run 49121116580 completed SUCCESS for the final v72 report.

## New evidence boundary
Two **separate GitHub-hosted Actions jobs** (matrix roles `a` and `b`) on the same pinned commit independently execute four real Node test subprocesses (v52, v54, v60, v61) with `NODE_V8_COVERAGE` enabled. Each job collects actual V8 coverage file URLs inside `research/brace/` and SHA-256 hashes the source bytes at those paths. Test entry and primary implementation module must each be observed.

Each role emits an independently stored JSON receipt with the exact pinned commit, GitHub run ID and attempt, job role, commands, process exit codes, stdout/stderr hashes, and observed source module hashes. A third job downloads both artifacts using `actions/download-artifact@v4`, verifies each receipt against the checked-out files, rejects the same role, differing commit/attempt/run identity or mismatched module maps, and publishes a separate comparison JSON artifact.

Fifteen adversarial fixture tests exercise mismatches, source tampering, missing suites, false custody/physical recovery, invalid commands, and receipt hash manipulation.

## Important distinction
- This is **two GitHub-managed runner jobs**, not independent external witness domains.
- V8 coverage file URLs give runtime observation of reported JavaScript sources; their content hashes are computed after execution and do **not** cryptographically attest bytes at load time.
- V8 coverage may omit dynamically loaded modules or other runtime resources, and this does not prove total loaded-module closure.
- Two identical hashed module inventories do not establish operator independence, signed custody, physical cold recovery, or external finality.
- The two executions are separate jobs in one workflow run, **not** independent workflow runs or cold starts.

## Hosted qualification — December 13, 2026

The actual [BRACE v73 GitHub Actions run 49122370057](https://github.com/DavidWise01/convergence/actions/runs/49122370057) completed SUCCESS. Both separately executed observation jobs, the subsequent third-job receipt comparison, and the source/report exact HTTPS double-read passed.

The comparison job downloaded the two role-specific receipts, verified GitHub's artifact ZIP digests, validated exact commit/run/attempt identity and unchanged source hashes against the checkout, and reported the finality-preserving status `TWO_CI_JOB_MODULE_RECEIPTS_MATCH_FINALITY_HOLD`.

- Qualified workflow commit: `b2ab802cc4903846370d7a7ee487f769a0675e3d`.
- Observation A artifact: `16679826845`; ZIP digest `sha256:c32771da822ac1943a79ae26d6fca0c16d5017f99a66d6074ed871bd214d0c1d`.
- Observation B artifact: `16679462773`; ZIP digest `sha256:a344b43f8c428e9e12bb135f0f971b45f88caaa593b2951d30007ca1473a2394`.
- Cross-job comparison artifact: `16679906096`; ZIP digest `sha256:ad0dfc0f64463fb7d8f896ca737ed6db3b3360672884bcbc35b28de189d6fab8`.
- Canonical comparison JSON SHA-256 reported by the job: `c528b7ac8361ac880f21d8eaf2b7a7f846b8a1474e898879f144c7b17914fe08`.
- All four targeted suite module inventories matched across separate GitHub jobs.
- `sameAdministrativeDomain: true`; independent off-host witness and physical cold recovery: UNVERIFIED; external finality: HOLD.

This establishes **agreement across two real GitHub-hosted job executions**, not independent administrative custody, a second independent provider, an off-host power-loss experiment, or load-time cryptographic module attestation.

## Qualification gates
If any job fails or any artifact differs, STOP and diagnose. Only observed GitHub Actions success may qualify the software comparison. The published Pages report must not assert deployed success without a completed successful Pages run.

External finality: HOLD. Independent external custody: UNVERIFIED. Physical cold recovery: UNVERIFIED.

**Hegemonic. Diodic. Temporal.**
