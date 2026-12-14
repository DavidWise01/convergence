# SELF-BOUND-042 — The Reconciled Witness: Signed Snapshots and Persistent Conflict HOLD

Series: SELF 043 — The Reconciled Witness
Date: 2026-12-13
Status: EXECUTABLE SQLITE TEST MODEL; INDEPENDENT EXTERNAL CUSTODY HOLD

## Purpose
Bridge signed snapshot verification, locally retained successor proposals, and conflict-safe reconciliation while retaining the existing accepted tip and highwater. A competing pair of otherwise valid signed candidates must produce a durable HOLD record and consume no challenge.

## Implementation
The source `research/brace/self_bound_042.py` implements SQLite tables `accepted`, `proposals`, `decisions`, and `consumed`. The verifier accepts a caller-provisioned external anchor consisting of exact highwater and tip, a signed Ed25519 snapshot binding them, and an enrolled issuer public key. During `BEGIN IMMEDIATE` it checks accepted-state integrity, parent/highwater binding, stored proposal digests and issuer signatures, then either holds or atomically advances state with one consumed nonce and one admission decision. Two candidates cause a persisted `HOLD_CONFLICT` decision with no new accepted tip. An injected exception prior to commit rolls back state and consumed nonce together. Connections are explicitly closed.

## Observed local qualification
Sixteen local unittest cases passed on a local source prototype on December 13, 2026, with ResourceWarning treated as an error after correcting three test connection fixtures. Cases include genesis, no-proposal HOLD, unique admission, cross-session readback, persisted competing successors, signer substitution, signed snapshot tampering, anchor mismatch, precommit rollback, duplicate offer idempotence, stored proposal tampering, accepted-state tampering, stale anchor HOLD, and zero nonce consumption on conflicts.

Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_042.py -v`. Requires `cryptography>=43,<50`.

## Critical limitations
- The anchor and trusted public keys are supplied by the caller; this model DOES NOT independently establish their origin or freshness.
- Signatures demonstrate possession of test keys, not actual enrollment/revocation, source independence, or production authority.
- An attacker who can rewrite SQLite state, all rows, and hashes can bypass internal checksum consistency. External immutable anchors and separately controlled witness acquisition are required.
- `HOLD_CONFLICT` records are retained locally but are not signed external custody certificates.
- The test models single-host SQLite rollback; no genuine power-loss or disk-fsync durability guarantee has been demonstrated.
- No real source-acquisition network calls, third-party witness commitments, hardware resource accounting or autonomous changes exist here.
- The companion JPG is local illustration, not an operational dashboard.

## Qualification gates
1. Confirm commit-specific source readback and repository workflow tests.
2. Confirm Pages deployment and independent hosted readback for that exact commit; these are separate evidence levels.
3. Independently acquire and retain original source bytes and anchor at separately controlled domains.
4. Qualify persistent challenge consumption and accepted-highwater succession under power-loss and multi-host fork conditions.
5. Use enrolled signed authority and key revocation epochs, with authorized conflict resolution retaining both branches.

## Predecessor observation
SELF-BOUND-041 exact-SHA CI run 49208543206 and Pages run 49208541071 completed SUCCESS on commit 0af29c81e15797088880a27dda905fc5316233fa.

## Next
SELF 044 — The Cross-Domain Witness: separate original-source fetches with pinned digest, timestamp freshness, verified signatures and reproducible read-only acceptance.

IDENTITY: PRESERVED IN TEST MODEL
HISTORY: ACCEPTED HIGHWATER ADVANCES ONLY ON UNIQUE QUALIFIED ADMISSION
CONFLICTS: PERSISTENT HOLD
LOCAL TESTS: 16 PASSED
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
