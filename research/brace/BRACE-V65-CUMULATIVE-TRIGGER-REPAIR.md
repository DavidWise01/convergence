# BRACE v65 — Historical Cumulative Trigger Repair, Batch 3

## Completed edits
BRACE v29–v38 (ten cumulative GitHub Actions workflows) no longer have the recursive `research/brace/**` push trigger. Each now names the exact cumulative historical `.test.mjs` files from its real job command, their matching source-module paths, its report, `brace-ledger.mjs`, and its own workflow YAML. Manual `workflow_dispatch` remains.

## Qualification boundary
The v65 read-only scope checker requires each workflow to retain its exact cumulative test count (v29 has 29 test files through v38 with 38), corresponding source file triggers, its own YAML path, and a manual-dispatch trigger. It rejects duplicate, broad, nonliteral, or path-escaping declarations. Twelve adversarial regression cases are committed. Results must be observed in Python 3.12/3.13 CI before calling them PASS.

These triggers preserve the tests referenced in the workflow commands. Transitive dependencies and dynamically loaded source files must still be audited before anyone claims complete dependency-closure coverage.

## Existing queue and finality
Changing source YAML does not cancel earlier queued GitHub Actions runs, complete GitHub Pages deployments, or establish off-host custody. Older v2–v28 workflows may still cause unrelated build triggers. All actual historical job conclusions and the latest deployed page remain independently unqualified until read back.

Software test completion: PENDING.
Independent physical custody: UNVERIFIED.
Physical cold recovery: UNVERIFIED.
External finality: HOLD.

## Next bound
BRACE v66: repair v19–v28 in a bounded dependency-reviewed batch, then audit v2–v18 and obtain actual CI success results. On a failed job, stop and repair the root cause rather than accruing more synthetic qualification claims.

**Hegemonic. Diodic. Temporal.**
