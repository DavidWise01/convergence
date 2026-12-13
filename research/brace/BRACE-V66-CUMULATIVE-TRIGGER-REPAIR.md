# BRACE v66 — Historical Cumulative Trigger Repair, Batch 4

## Changes
Ten GitHub Actions workflows (v19–v28) had broad `research/brace/**` push filters. Those filters are replaced with explicit triggers for the actual cumulative `.test.mjs` files and matching implementation modules, each report, the shared `brace-ledger.mjs` source, and the corresponding workflow YAML. All ten retain manual `workflow_dispatch`.

The original cumulative test commands are preserved (v19 has 19 test files; v28 has 28). The v66 read-only auditor checks the literal path list, the original test command inventory, module and workflow-file trigger preservation, and existence of referenced source files. Twelve adversarial cases are included.

## Evidence and qualification
- Real GitHub Actions v65 qualification run 49053965066: completed success (observed before this change).
- Pages run 49053976541: completed success (observed before this change).
- v66 source and workflow repairs: committed, but v66 CI and Pages outcomes must be independently checked.
- Prior queued and cancelled run inventory: not automatically resolved or qualified by YAML edits.
- v2–v18 still need trigger repair, with attention to transitive dependencies.
- The explicit source trigger set does not establish complete dynamic import closure.
- Independent external custody: UNVERIFIED.
- Physical cold recovery: UNVERIFIED.
- External finality: HOLD.

## Next
v67: review v9–v18 trigger scope while preserving all historical cumulative test commands. For any actual failed CI result, STOP and assess first; successful source qualification cannot be substituted for independent custody qualification.

**Hegemonic. Diodic. Temporal.**
