# SELF-BOUND-047 — The Recovered Bridge: Process-Termination Custody Tests

Series: SELF 048 — The Recovered Bridge
Date: 2026-12-14
Status: EXECUTABLE LOCAL PROCESS-EXIT PROTOTYPE; INDEPENDENT CUSTODY HOLD.

## Advancement
The new source `research/brace/self_bound_047.py` creates a local SQLite accepted-state ledger, full predecessor-linked receipt chain and one-use challenge table. On an eligible successor, `BEGIN IMMEDIATE` and one commit update accepted owner, highwater, epoch, tip, receipt, and challenge consumption together. The source uses `PRAGMA synchronous=FULL` and `journal_mode=DELETE`.

Tests launch a **real second Python process** through `subprocess.run`. The worker uses `os._exit(37)` immediately after staged SQL updates and before COMMIT, or `os._exit(38)` after COMMIT. The parent reopens the database with a new connection and verifies recovered history and replay behavior.

## Locally observed qualification
14/14 tests passed with `-W error::ResourceWarning` after correcting unclosed database connections in the tamper tests. Tests:
1. Genesis retention.
2. Normal commit and reopen.
3. Actual subprocess exit before commit, followed by rollback and successful fresh submission.
4. Actual subprocess exit after commit, followed by accepted highwater readback.
5. Nonce replay rejected after child process exit.
6. Stale predecessor HOLD.
7. Missing evidence HOLD.
8. Unauthorized successor REJECT.
9. Rejection preserves unconsumed challenge.
10. External pinned-state mismatch rejected.
11. Second epoch across process restart.
12. Tampered accepted tip detected.
13. Deleted receipt detected.
14. Unconsumed challenge inconsistency detected.

Run: `python -W error::ResourceWarning -m unittest research/brace/self_bound_047.py -v`. Python 3.12 standard library only.

## Trust and durability boundary
- Real **process termination** is tested, but not physical power loss, controller-cache failure, corruption of journal/WAL, filesystem loss, device fsync behavior, or independently hosted replication. No claim of real-world crash-safe custody beyond this process-exit scenario.
- `authorized` and `evidence` are Boolean assertions from the caller, not verified Ed25519 signatures, original-source provenance or independently acquired witness receipts.
- The owner keys in this step are illustrative strings and are not enrolled cryptographic identities.
- `expected` is a caller-supplied checkpoint, not a separately authenticated external anchor.
- The chain of SHA-256 digests only detects some local corruption and is not tamper-proof against a malicious database administrator.
- No real governance, autonomous agent control, or independent external finality is demonstrated.

## Publication gates
Check code and spec readback against the exact commit, executable CI at that SHA, Pages deployment status at that SHA, and separate hosted readback. Neither a CI success nor Pages success implies durable independent historical custody.

## Next
SELF 049 — The Independently Recovered Bridge: combine process-exit atomicity with independently authenticated source and signer evidence, then evaluate remote disaster recovery.

IDENTITY: PRESERVED IN TEST MODEL
HISTORY: PROCESS-EXIT RECOVERABLE IN LOCAL SQLITE
CHALLENGE CONSUMPTION: TRANSACTIONALLY TESTED
POWER-LOSS DURABILITY: HOLD
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
