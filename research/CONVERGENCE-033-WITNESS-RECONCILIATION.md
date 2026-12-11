# CONVERGENCE-033 — Interrupted Witness Acknowledgment Reconciliation

## Scope

Two separate processes (coordinator and witness) exchange a source-bound request and a retained acknowledgement; the witness uses a separate SQLite file and its own SHA-256 receipt chain. **This is a simulated separate-process witness on one shared runner, NOT independently governed custody.**

The initial local record must already be committed and its local highwater consistent per CONVERGENCE-032. A single exact source/certificate record is the bounded qualification (ordinal 1), not a claimed general multi-party distributed consensus protocol.

## Admission and recovery

1. Coordinator reopens the local SQLite ledger and checkpoint and insists upon exact tip/count agreement.
2. Request includes the local nonce, predecessor, exact local tip, source SHA-256, certificate SHA-256, ordinal, and a domain separator.
3. Separate witness process checks the expected witness predecessor and local predecessor, then records a canonical request and chained receipt in its own SQLite transaction.
4. Coordinator reads back the exact witness receipt and writes a local ACK file using fsync, atomic rename, and directory fsync.
5. If the coordinator exits **after witness commit but before local ACK**, it must not send a new challenge or invent a response. A dedicated reconcile operation reads the original retained witness request/ACK, matches the original local record exactly, and only then installs the previously missing local ACK.
6. A competing witness tip, competing local predecessor, swapped source hash, repeated request, stale ACK, missing original source, or altered retained witness digest must fail closed.

The simulated witness does **not** independently re-run the mathematical source/certificate calculation. That was performed by the original local CONVERGENCE-030 verifier. Source/certificate identities are bound by digests; independent mathematical verification, external authentication, and custody remain separate requirements.

## Interrupted hard-exit controls

Real child-process os._exit(81): witness receipt committed but local ACK absent. Recovery is HOLD until exact reconciliation consumes the original witness record.

Real child-process os._exit(82): witness ACK and local ACK retained. Reopen and check retained consistency without issuing a new witness challenge.

Fourteen tests cover absent witness; normal subprocess delivery; interruptions before/after local ACK; recovery; duplicate request; stale or competing witness; competing local tip; witness tampering; local ACK tampering; local highwater rollback; reconciliation without a witness; repeated reconciliation; and a substituted source hash.

## Mathematical and custody limits

Original historical HJC-125 matrices and HJC-132 ZIP: **HOLD**. Original joint reconstruction: **HOLD**. Separate trust-domain witness and genuine external finality: **HOLD**. Real hardware loss: **UNTESTED**.

The local filesystem/SQLite WAL semantics and two Python processes alone do not establish independent third-party observation, cross-machine reliability, or an unforgeable signature.

## Qualification

PYTHONPATH=research/shadows029:research/shadows030:research/shadows031:research/shadows032:research/shadows033 python -m unittest discover -s research/shadows033 -p 'test_*.py' -v

**Next CONVERGENCE-034:** immutable request/ack readback witnesses and external-domain enrollment, with fail-closed refusal when independent receipts or identity are unavailable.
