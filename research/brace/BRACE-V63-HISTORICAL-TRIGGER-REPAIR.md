# BRACE v63 — Historical Workflow Trigger Repair Batch 1

## Actual repository repairs
The v63 batch narrowed broad push triggers for BRACE v49–v58 (ten workflows) to exact implementation files, tests, reports and required dependencies. All ten retained their manual `workflow_dispatch` trigger. v59–v61 were already narrowed in BRACE v62.

The old `research/brace/**` wildcard made unrelated BRACE commits enqueue many workflows repeatedly; narrowing these ten prevents that class of incidental future trigger for these workflow definitions. It does not delete or cancel existing queued runs.

The read-only `brace_ci_scope_v63.py` gate compares the real v49–v58 workflows against a locked dependency manifest, rejecting unexpected wildcards, missing dependencies, duplicate paths, absent manual dispatch, and broadening. Twelve adversarial fixture tests are authored and committed; execution must be confirmed in GitHub Actions.

## Qualification
- Ten workflow YAML repairs: COMMITTED.
- Scope checker and 12 tests: COMMITTED.
- Exact source readback: separately observable from GitHub.
- GitHub Actions test PASS: PENDING until CI completes.
- Earlier v2–v48 workflows: NOT YET SCOPED BY THIS BATCH; may still trigger on every BRACE commit.
- Previous queued runs: REMAIN UNRESOLVED.
- Independent custody, physical cold recovery and external finality: HOLD.

## Next step
Audit earlier workflows in small dependency-reviewed batches, fix broad triggering only where each original dependency can be retained, and then verify actual historical job conclusions. No successful CI or deployed Pages assertion is inferred from a commit.

**Hegemonic. Diodic. Temporal.**
