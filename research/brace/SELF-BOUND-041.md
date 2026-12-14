# SELF-BOUND-041 — The Conserved Witness: Durable Local Highwater and One-Use Challenge Conservation

Series: SELF 042 — The Conserved Witness
Date: 2026-12-13
Status: LOCAL EXECUTABLE TEST MODEL; INDEPENDENT WITNESS ACQUISITION, PRODUCTION CUSTODY AND EXTERNAL FINALITY HOLD.

## Scope
The Python prototype `research/brace/self_bound_041.py` combines accepted-state, SHA-256 predecessor-linked receipts and one-use challenge status in a local SQLite database. A successful proposal advances a monotonic ordinal, changes the accepted tip, appends the receipt and marks the challenge consumed in a single `BEGIN IMMEDIATE` / `COMMIT` transaction. Stale predecessor or highwater, missing evidence flags, competing candidate counts, authorization failure, invalid source digest or resource deficit cannot advance accepted state.

The `read` path recomputes accepted-state digest and full receipt chain from genesis and checks that each recorded nonce remains marked consumed. It can compare retained highwater and accepted tip to separately supplied expected pins. Pins are provided as caller inputs: their true external anchoring and authenticity are NOT established by this file.

## Local test qualification observed
Eighteen Python unit tests passed locally, with the final run executed with Python resource warnings treated as errors. Initial testing exposed SQLite ResourceWarning for unclosed connections; the code was corrected to close connections deterministically and tests rerun cleanly. Cases include initial state, commit/reopen, replay across restart, sequential highwater, stale predecessor, stale highwater, external pin mismatches, missing evidence HOLD, unauthorized refusal, competing candidates HOLD, reserve deficit, bad source digest, rollback and nonce reuse after injected precommit error, altered receipt detection, deleted receipt detection, inconsistent challenge status and rejection preserving available nonce.

Run: `python -W error::ResourceWarning -m unittest research/brace/self_bound_041.py -v`.

## Qualification boundaries
- SQLite `synchronous=FULL` and exception-based rollback are NOT evidence of true power-loss durability on the deployment platform.
- The source digest is supplied by the caller, not independently fetched or externally anchored.
- `authorized`, `evidence_present`, and `witness_candidates` are caller claims; no real signing, authorization checks, or independent source-acquisition evidence is implemented in this prototype.
- The tip/digest chain is local and modifiable by anyone with database control; SHA-256 alone cannot replace independent witness custody.
- Conflict handling merely holds on a caller-supplied candidate count, not on a persistent, signed competing-succession ledger.
- Resource usage is an abstract integer budget, not a physical energy/materials audit.
- The corresponding JPG is illustrative, not an operational monitor.

## Next tests
1. Publish signed original evidence and externally pinned retained highwater with immutable source provenance.
2. Tie locally retained challenge consumption to real credential authority and one-use cross-session recovery.
3. Independently acquire original evidence from separately controlled domains and retain receipts with acquisition metadata.
4. Inject actual process termination, host restart, storage faults, competing successor signatures, and malicious rewritten source.
5. Verify exact-Git-SHA CI, Pages deployment and independent hosted HTTPS readback separately before crediting publication.
6. Preserve predecessor source and user-authorized privacy constraints when pruning or sealing history.

## Predecessor observations
SELF-BOUND-040 exact-SHA GitHub CI run 49199489003 and Pages workflow 49199486566 both completed successfully for 44d0166d33fa7be5f3a3a1fede909a0396f179ac. This is not independent real-world evidence acquisition.

## Next
SELF 043 — The Reconciled Witness: verified persisted conflict records, signed highwater snapshots and external anchor comparison.

IDENTITY: UNCHANGED IN TEST MODEL
HISTORY: RETAINED IN LOCAL SQLITE
CHALLENGE CONSUMPTION: TRANSACTIONALLY TESTED
EXTERNAL ACQUISITION: HOLD
REAL CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
