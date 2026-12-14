# SELF-BOUND-055 — Witness Succession Highwater

**Series:** SELF 056 (Julia set, c = -0.74543 + 0.11301i)
**Date:** 2026-12-14
**Status:** Bounded local cryptographic / SQLite qualification, not independent custody.

## Objective
Preserve a pinned signed genesis and monotonically nondecreasing highwater through a dual-signed Ed25519 witness key rotation. Retain the new authority key, highwater, tip, next epoch, receipt, and consumed one-use challenge together in one SQLite transaction.

## Protocol
1. Verify a supplied root public key and exact genesis record digest (trusted pins must originate outside this test).
2. Reconstruct history by reading the retained genesis and every signed successor record in sequence; compare to the state row and nonce table.
3. Require the externally supplied checkpoint (epoch/highwater/tip/key) to match the accepted local state before admitting a successor.
4. Require predecessor and successor Ed25519 signatures over the same canonical transition payload. Bind parent tip, parent highwater, parent epoch, successor epoch, successor key, unchanged original-source digest, new tip/highwater, and unique challenge.
5. Reject highwater decreases, epoch skips, key substitution, stale parent, replay, and corrupted receipts.
6. Use BEGIN IMMEDIATE and reverify inside the SQLite write transaction before updating receipts, consumed challenge, and accepted state. Roll back all modifications on an injected precommit fault.

## Qualification boundary
- Python unittest: **18 scenarios pass locally**, resource warnings treated as errors.
- Reopen SQLite and verify two successive key rotations, replay refusal, integrity and rollback refusals.
- Does not perform a hard process-kill test in this step; prior SELF-BOUND-047 exercised process exits.
- The reference prototype provides no independent externally retained highwater, independently enrolled custodians, threshold signing, or power-loss certification.
- The source labels a mismatch with external expected checkpoint as HOLD_ANCHOR.
- SQLite transaction acceptance is **local** and is not independent external finality.
- Distinct organizational control is NOT established by synthetic keys or database paths.

## Invariants
`next_epoch = epoch + 1`
`new_highwater >= accepted_highwater`
`signed_parent_tip = retained_tip`
`nonce NOT IN retained_consumed_nonces`

## Artwork
The SELF 056 JPG is rendered using the numerical Julia recurrence `z(n+1) = z(n)^2 + c`, with `c=-0.74543+0.11301i`. Julia filaments depict branching potential while signing epochs and saved highwater remain distinct in the verification protocol.

**External finality: HOLD.**
