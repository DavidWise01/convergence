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

## Qualification gates
If any job fails or any artifact differs, STOP and diagnose. Only observed GitHub Actions success may qualify the software comparison. The published Pages report must not assert deployed success without a completed successful Pages run.

External finality: HOLD. Independent external custody: UNVERIFIED. Physical cold recovery: UNVERIFIED.

**Hegemonic. Diodic. Temporal.**
