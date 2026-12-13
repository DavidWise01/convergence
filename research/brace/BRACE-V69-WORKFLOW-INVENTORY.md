# BRACE v69 — Repository-Wide Workflow and Dependency Inventory

## Verified predecessor
GitHub Actions run 49115908377 (BRACE v68) completed successfully. The corresponding latest Pages run 49115921868 for commit a3fb2c5eae518ffc149d495f49f4b033d3584b02 also completed successfully.

## Scope
This stage audits all `.github/workflows/*.yml` and `.yaml` files in the checked-out repository, not just BRACE. It classifies:
- BRACE workflows (base receipt and brace-vN).
- All other workflows and their broad path filters; these are reported for review, **not automatically modified**.
- BRACE workflow explicit source paths and missing paths in the checkout.
- BRACE directly referenced cumulative test files and missing push triggers.
- A conservative sample of direct, relative JavaScript imports from explicitly triggered files, flagging missing paths and uncovered imported files.
- Manual workflow dispatch.

The report explicitly makes **no** claim of complete transitive/dynamic dependency closure. A direct import scan is a warning and audit lead only. Underlying CI statuses must be verified separately using GitHub Actions API with immutable run identities. A completed successful workflow does not establish operator independence, physical power-loss recovery or external finality.

## Operator
`python research/brace/brace_workflow_inventory_v69.py .` prints a machine-readable manifest. It exits nonzero on clearly broad/missing original BRACE workflow test triggers; unresolved dependency references produce `HOLD_DEPENDENCY_REVIEW`. Any failure must be investigated before promoting CI qualification. Repository-wide non-BRACE wildcard patterns are retained as auditable candidates, rather than silently rewriting other project automation.

## Existing verified examples
The non-BRACE workflows `recursive071.yml` and `shadows039.yml` have project-scoped wildcard triggers. Those may be deliberate because they follow their own source directories; they are recorded without assuming a defect.

## Hosted qualification readback (December 13, 2026)
The initial v69 workflow run 49118367707 failed after all ten unit tests passed: a **non-BRACE workflow with nonliteral path syntax** caused a parser-wide stop. The parser was corrected to remain strict for BRACE paths while treating unsupported non-BRACE syntax as review material. Regression coverage was added.

Corrected run 49118448098 completed SUCCESS. The preceding corrected run 49118431581 also completed SUCCESS. Its Python 3.12 job log recorded:

- 125 repository Actions workflows scanned.
- 69 BRACE workflows, with **zero BRACE trigger faults**.
- 48 non-BRACE workflows containing broad path filters. These are review candidates, not automatically defective.
- Four BRACE workflow dependency-review items: `brace-v52.yml`, `brace-v54.yml`, `brace-v60.yml`, and `brace-v61.yml`.
- `externalFinality: HOLD`; direct import screening is not full transitive dependency closure.

The initial failed run remains part of the immutable CI history; it is not retroactively a PASS.

## Finality
BRACE source-level CI: qualification pending for this v69 commit.
Independent operator control: UNVERIFIED.
Physical cold restart: UNVERIFIED.
External finality: HOLD.

**Hegemonic. Diodic. Temporal.**
