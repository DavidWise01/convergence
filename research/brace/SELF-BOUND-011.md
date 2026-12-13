# SELF-BOUND-011 — The Persistent Self: Durable Checkpoints and Recovery

Series: SELF 012 — The Persistent Self
Date: 2026-12-13
Status: SPECIFICATION ONLY — IMPLEMENTATION AND EXECUTABLE QUALIFICATION HOLD

## Purpose
Build a crash-recoverable, append-only chain of qualified state transitions without rewriting identity or accepted history. An independent witness must be genuinely independent by trust domain, not simply a second derived reflection or local process.

## Persistent state
SELF_n = (identity_id, accepted_state_digest_n, history_tip_n, checkpoint_n, frame_version, evaluation_suite_version)

A canonical checkpoint C_n binds:
- immutable identity_id and chain genesis digest;
- monotonically increasing sequence n, unique checkpoint identifier;
- predecessor C_(n-1) digest (genesis excepted);
- exact digest of accepted state bytes and authorized state schema;
- append-only ledger tip, retained highwater and last committed one-use challenge identifier;
- qualification decision, test suite version, source/candidate digests and source provenance;
- issuer key identifier, signature algorithm, signed canonical payload digest, and signature;
- independent witness identifiers, records and readback evidence where required.

Do not claim a signature exists merely by specifying its fields. Verification must authenticate key enrollment and authority for the relevant epoch.

## Checkpoint admission
1. Verify original genesis and the entire required retained predecessor lineage before successor admission.
2. Verify issuer authorization, signature, state and receipt bytes, historical highwater and version bounds.
3. Reject absent or stale predecessor, forks at a previously finalized ordinal, duplicate consumed challenges, mismatched history bytes, and truncated retained records.
4. Stage state and receipt in a durable transaction; fsync files and containing directory or use a storage engine with appropriately tested atomic durability guarantees.
5. Commit one-use challenge consumption, successor checkpoint, accepted state pointer, and highwater together as one crash-safe state transition.
6. Return ACCEPTED only after successful durable commit and independently required reads. If remote witnessing is mandatory and missing, return HOLD, not ACCEPTED.
7. Every failed attempt receives an append-only denial receipt in a separately qualified failure log without replacing the accepted tip.

## Recovery protocol
- Read retained highwater and checkpoint index from durable storage; never trust a caller-supplied tip.
- Verify signed genesis, all required predecessor links, canonical payload digests, key enrollment and authority intervals.
- Read accepted state bytes, independently recompute their digest, and verify historical continuity.
- Detect incomplete transactions; replay committed journal entries idempotently, discard uncommitted staging entries.
- If multiple retained tips compete, do not choose arbitrarily: HOLD and require independent checkpoint reconciliation.
- Resume only from the highest fully verified, durable, authorized checkpoint. Preserve any observed invalid records for audit.
- If genesis or historical source is unavailable, HOLD; don't synthesize a recovery chain.

## Safety properties
- Identity is not a coordinate, state digest, or witness name.
- An append-only ledger is insufficient without authenticated original ancestry and durable replay protection.
- Highest numeric sequence is not necessarily highest qualified highwater.
- A mirror of source data is not automatically an independent witness.
- Geometric floating-point round-trip tolerances do not replace exact archival byte commitments.
- Checkpoints must include time-bound signer authority, not merely successful signature arithmetic.
- Immutable history and independent external finality remain HOLD until observed proof qualifies them.

## Required tests — prospective, not executed
1. Complete valid genesis-to-successor readback and identity preservation.
2. Truncated chain, modified predecessor, swapped state bytes, forged signature, unauthorized signing key.
3. Duplicate challenge use, stale highwater, competing branch and rollover edge cases.
4. Power-loss injection at every journal step, including before and after pointer installation.
5. Repeated recovery idempotence and preserved one-use consumption.
6. Remote witness replay, source laundering, witness divergence and missing witness.
7. Independent HTTPS source and published hosted readback of exact commit.
8. Retention at resource ceiling must fail closed without altering admitted history.

## Next
SELF 013 — The Custodial Self: signed authority succession, witness independence, cross-session replay refusal, competing checkpoints.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
