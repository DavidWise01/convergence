# SELF-BOUND-046 — The Custody Bridge: Atomic Signed Succession

Series: SELF 047 — The Custody Bridge
Date: 2026-12-14
Status: LOCAL EXECUTABLE TEST MODEL; EXTERNAL CUSTODY FINALITY HOLD.

## Purpose
Combine SELF-BOUND-045's two-signature, signed-genesis, epoch-pinned successor qualification with a local SQLite transaction. A qualifying handoff installs the new accepted authority, advances historical highwater and epoch, retains its signed candidate, consumes its one-use challenge and appends a decision record in one transaction. On failure it rolls back rather than introducing a partially installed successor.

## Implementation
The new module `research/brace/self_bound_046.py` imports `self_bound_045.py` from the same directory. Its `CustodyBridge` stores accepted state and content digest, issued challenge statuses, retained signed proposals, admission lineage, and decision records. `read` rebuilds every accepted handoff from the pinned signed genesis and retained signed proposals, checking both signatures, exact predecessor, epoch and highwater, canonical state digest, and consumed challenge status.

`reconcile` accepts an externally supplied anchor (tip, highwater, epoch). A stale anchor produces HOLD without mutation. Multiple independently valid competing proposals produce a persisted `HOLD_CONFLICT` decision, consume no challenges, and preserve the accepted state. One qualifying candidate triggers a single SQLite `BEGIN IMMEDIATE` transaction that updates nonce state, admission history, accepted authority and decision. An injected exception just before COMMIT demonstrates rollback under a controlled Python exception.

## Observed local tests
**20/20 tests passed** on the initial source in a local Python 3.13 container, using `python -W error::ResourceWarning -m unittest self_bound_046.py -v` from the source directory. The first invocation from outside the source directory produced an import-path error; running from the source directory fixed it and the complete suite passed. Local tests exercised original signed-genesis readback, successful first and second epoch, reopening the accepted record, replayed challenge status after restart, stale external anchor, missing candidate, persistent conflicting successors, no nonce consumption on conflict, forged old/new signatures, unissued nonce, duplicate offer idempotence, precommit exception rollback and re-acceptance, changed history row, corrupted accepted digest, deleted admission, tampered nonce status, wrong trusted genesis root, and staging without mutation.

Run from the repository root:
`(cd research/brace && python -W error::ResourceWarning -m unittest self_bound_046.py -v)`
Dependency: `cryptography>=43,<50`.

## Crucial trust limits
- All signer keys and the genesis are synthetic/local and trust anchors are supplied by the caller; real key enrollment and authorization scope are not independently proved.
- SQLite is a single local trust domain. Its hash chain detects some corruption but cannot resist a party able to rewrite all records and hashes.
- `PRAGMA synchronous=FULL` and an injected Python exception are NOT actual power-loss, disk-failure, or remote custody qualifications.
- The database includes historic signed handoffs but no independent external original-ledger acquisition or anchored retained highwater.
- Conflict evidence is persisted locally but not yet signed and published to a separately controlled witness archive.
- The prototype is bounded model infrastructure, not an autonomous production system.
- The accompanying JPG is original locally rendered illustration, not evidence of actual CI execution or hosted Pages.

## Next mandatory gates
1. Confirm exact committed Python source and documentation readback.
2. Run exact-SHA GitHub Actions tests and record their result independently of local tests.
3. Confirm Pages deployment for the exact SHA, then retrieve actual hosted proof bytes independently.
4. Add process-kill and power-loss simulations, crash-safe checkpoint recovery, independent external highwater, and authenticated witness acquisition.
5. Enroll independent signer authority, revocation and epoch rules; retain competing signed forks across distinct systems.

## Predecessor verification
SELF-BOUND-045 GitHub Actions run 49293240756 and Pages run 49293236646 both completed SUCCESS at commit e9aa5ef77a2909873ee26f627a3bdd1b5b727b3e. This does not establish independent external custody.

## Next
SELF 048 — The Recovered Bridge: process termination, WAL recovery, externally pinned checkpoint readback, conflict retention and replay testing.

IDENTITY: PRESERVED IN TEST MODEL
HISTORY: REVERIFIED FROM STORED SIGNED ADMISSIONS
EPOCH/HIGHWATER/NONCE: ATOMIC LOCAL TRANSACTION
TESTS: 20/20 PASS LOCALLY
CI / PAGES: VERIFY AT FINAL EXACT SHA
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
