# BRACE v68 — Final Early-Workflow Trigger Repair

## Live predecessor check
BRACE v67 Actions run 49067660438 and GitHub Pages run 49067667178 were observed as completed success before this batch. These establish real hosted software workflow and Pages results, not independent custody.

## Trigger remediation
The original BRACE base receipt workflow `.github/workflows/brace-receipts.yml` and seven cumulative workflows `brace-v2.yml` through `brace-v8.yml` have had `research/brace/**` replaced by explicit original tests, matching module source paths, version-report files where applicable, and each workflow's own YAML path. The original Node test commands and `workflow_dispatch` remain.

The audit `brace_ci_scope_v68.py` screens all eight workflow definitions for cumulative test-file and source triggers, literal paths, absent wildcard/duplication/escapes, and manual dispatch. Twelve adversarial source-level regression tests are committed.

## Exact qualification boundary
- v68 software checker and test source: COMMITTED; execution must be observed.
- v68 Pages source HTML: COMMITTED; live deployment must be observed.
- Historical workflow source push filter remediation: finished for the 61 original BRACE workflow files through v62, **but** transitive dependencies and newly introduced workflow definitions require separate audit. This scope count does not claim that every Actions workflow in the repository is now correctly configured.
- Queued and cancelled historical CI runs remain separate from Git source changes.
- Independent real-world custody and externally witnessed power-loss recovery remain unverified.
- External finality remains HOLD.

## Next qualification
BRACE v69 should audit the entire Actions workflow inventory (including all new v63-v68 workflows) for any remaining broad trigger filters and inspect actual successful, failed, cancelled and queued runs. STOP on concrete CI failures and repair them before further engineering work. No synthetic tests may be promoted to physical finality.

**Hegemonic. Diodic. Temporal.**
