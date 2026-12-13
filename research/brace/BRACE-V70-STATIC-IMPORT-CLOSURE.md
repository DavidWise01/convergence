# BRACE v70 — Four Workflow Static Import Closure Repairs

## Qualified predecessor
BRACE v69 repository-wide audit completed SUCCESS on corrected run 49118448098, and Pages deployment run 49118505857 completed SUCCESS. The original v69 failed run 49118367707 remains recorded as failure.

The v69 hosted inventory screened 125 workflows, identified 69 BRACE workflows with zero broad-trigger faults, 48 non-BRACE directory patterns for review, and **four source-dependency trigger holds**: v52, v54, v60, v61.

## Actual repairs
- v60 and v61 omitted the shared `research/brace/brace-ledger.mjs` imported by their verifier and test source. Their triggers now explicitly include it.
- v52 and v54 referenced older witness modules (`brace-live-readback-v33.mjs` and `brace-cross-origin-v23.mjs`) but omitted further ancestors reachable through source imports. Each now also triggers on the imported `brace-offhost-highwater-v32.mjs`, `brace-administrator-v31.mjs`, `brace-external-custody-v30.mjs`, `brace-cold-start-v29.mjs`, `brace-reciprocal-escrow-v28.mjs`, `brace-retained-recovery-v27.mjs`, `brace-recovery-challenge-v26.mjs`, `brace-operator-custody-v25.mjs`, `brace-service-enrollment-v24.mjs`, and `brace-sqlite-v15.mjs`.

## Qualification
`brace_import_closure_v70.py` reads real YAML trigger lists and recursively follows static relative JavaScript module imports, ensuring each reachable source file exists and appears as an explicit trigger. Its checks reject missing transitive files, duplicate paths, broad globs, path traversal, unquoted paths, and missing manual dispatch. Ten adversarial tests are committed for Python 3.12/3.13 execution.

A successful static import scan **does not** prove dynamic module resolution, Python imports, external network access, full runtime test history, independent custodian authority or physical power-loss recovery. Those remain separate qualification boundaries.

## Promotion rule
- A GitHub Actions job that fails must be diagnosed and corrected before declaring software closure PASS.
- A queued or cancelled run is not a successful run.
- GitHub Pages is published only after the actual Pages deployment completes.
- External finality is HOLD.

## Next
BRACE v71 should reconcile the entire BRACE workflow inventory after v70 closure repairs and compare the four corrected workflow revisions with their actual Actions job outcomes. Review broader non-BRACE workflows separately.

**Hegemonic. Diodic. Temporal.**
