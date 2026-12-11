# CONVERGENCE-028 — Original certificate member selection

**Qualification boundary: historical original still HOLD.**

## Investigation

CONVERGENCE-027 established that the historical HJC-132 ZIP was not present in the inspected public TOPH Cortex tree, releases, Actions artifacts, or named Library search. HJC-132 says the archive was separately delivered and does not publish archive bytes in Git. None of these missing inputs can be generated from the narrative summaries.

## Exact byte custody

When historical ZIP bytes are recovered, the 028 verifier:
1. Rejects archive absence or any byte mismatch with the frozen HJC-132 ZIP SHA-256 c0865896f911a4b6595de24d022df0ab0d9473f7e8c949237c132d8964c032bc.
2. Requires a **separately pinned** selection JSON (path, original member SHA-256, source repository and commit).
3. Rejects unsafe archive paths, duplicates, missing members, oversized members and selected-member SHA mismatch.
4. Demands an original-projections JSON schema and source provenance consistency, then uses CONVERGENCE-026's **exact rational** projector idempotence, symmetry, rank and joint-kernel checks.
5. Returns exact common-kernel dimension only after these gates pass.

**Important:** the historical HJC-132 ZIP may not contain a six-matrix JSON bundle in this format. This pipeline will correctly return HOLD until a historical, independently authenticated format adapter is supplied. It does not forge one.

## Tests and limitations

Eight adversarial tests use synthetic ZIP byte fixtures for absent source, archive mismatch, selector mismatch, member mismatch, missing member, traversal, invalid bundle, and forged provenance.

The archival digest and a member pin establish byte identity **only given trusted pins**; the schema and numerical checks do not establish that a newly packaged bundle is historically original. Source-level chain of custody must be independently checked.

Run with PYTHONPATH=research/shadows026:research/shadows028:

`python research/shadows028/extraction028.py <original.zip> <selector.json> <trusted-selector-sha256>`

Source: https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-132-PORTABLE-CERTIFICATE-FREEZE.md

**Next bound:** recover actual HJC-132 ZIP archive bytes and independently derive a source-format adapter, rather than assuming a synthetic JSON format matches historical source.
