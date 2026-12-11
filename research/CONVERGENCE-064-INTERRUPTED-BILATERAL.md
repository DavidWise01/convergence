# CONVERGENCE-064 — Interrupted Bilateral Consumption and Cross-Session Recovery

## Protocol

CONVERGENCE-064 continues the authenticated CONVERGENCE-063 dual-custodian consumption chain by testing interruption **between** the two separately committed one-use witness acknowledgments. Both original 061 source chains and the original signed 062 commitment are requalified before a recovery status can be reported. The 062 SQLite archive is reopened and audited against an operator-supplied trusted highwater.

The read-only 064 auditor verifies the exact SHA-256-pinned canonical signed consumption originals for custodians A and B, including Ed25519 signatures, role-specific challenge statements, the original 062 proof digest, nonce, ordinal, preceding one-use journal highwater and other custodian key fingerprint. It rereads each original from two pinned HTTP(S) publication URLs. It then opens and audits each custodian's own SQLite WAL/FULL journal against **its separately supplied trusted tip**, recording whether the exact signed original was committed, and reopens both databases to confirm a second readback.

Three explicit states are supported: `UNCONSUMED_HOLD` (neither original consumed), `PARTIAL_HOLD` (only one original consumed), and `BILATERAL_RETAINED` (both original receipts consumed and identical to their published sources). The separate `reconcile` gate calls the full original CONVERGENCE-063 verifier only when bilateral retention is confirmed. A partial acknowledgement must never be treated as independent finality or automatically replaced by an invented signature.

## Actual process-interruption test

A test-controlled child process opens custodian A's original ledger, performs a signed one-use SQLite COMMIT, writes the resulting highwater to a local marker, and calls `os._exit(79)` **before B acknowledges**. The parent separately reopens the two witness journals, revalidates the original signed sources and confirms `PARTIAL_HOLD`. Then B's original signed acknowledgment is consumed through the existing signed one-use path, without rewriting A's committed history. A subsequent complete reconciliation requires both source-original bytes and both retained tips to agree; replay of B is refused.

Other tests address B-only interruption, missing or altered signed originals, deleted A history, tampered B signature, substituted highwater, duplicate witness database path, stale signed 062 history and forbidden custody/finality promotion.

## Evidence limits

The two signed custody receipts come from **locally generated fixture keys**, two separate local SQLite files and localhost HTTP services. The abrupt exit qualifies process-level interruption **after A's committed transaction**, not machine power loss, atomic two-phase commit, physically independent custody, or authentic external institutional administration. CONVERGENCE-064 is observation-only; it never signs, executes, automatically retries, compensates, deploys or modifies model weights.

`independent_custody=UNVERIFIED`, `external_finality=HOLD`, `deployment=HOLD`. HJC-125/HJC-132 original production custody remains unavailable.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/recursive064:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive064 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-065

Qualify an interruption after one custodian's initial authentication but before receipt persistence, a post-commit power-restart witness workflow, and operator-supplied truly externally retained signed highwater. Missing original independently administered evidence must continue to HOLD.
