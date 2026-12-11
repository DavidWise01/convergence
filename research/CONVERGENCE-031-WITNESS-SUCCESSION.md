# CONVERGENCE-031 — Durable Exact Reconstruction Witness Succession

CONVERGENCE-031 consumes a verified CONVERGENCE-030 replay result and records its source SHA-256, certificate SHA-256, pair commitment, joint rank, common-kernel dimension, uniqueness result and a one-use nonce in a SQLite WAL/FULL transaction.

## Local invariant

Let h0 be fixed GENESIS; each retained receipt commits to its predecessor, ordinal, nonce, source and certificate hashes, pair hash, rank, nullity and reconstruction flag. The audit method checks each row, and compares the final result against a separately supplied expected highwater tip. Admission rejects duplicate nonces and duplicate source/certificate pairs.

Every admission runs independent CONVERGENCE-030 exact verification before attempting the registry transaction. Failed verification does not consume a nonce. Restart reads the stored rows.

The local ledger is **not an external trust anchor**. Whole-file rollback or a modified database and simultaneously modified expected tip cannot be excluded without independent custody.

## Exact mathematical boundary

The combined map is injective iff its stacked matrix has full column rank. Nullity is original input dimension minus independently replayed exact rank. A kernel vector alone proves non-injectivity but not the exact nullity; CONVERGENCE-030 recomputes complete rank.

HJC-125's original six rank-29 matrices remain unavailable; the historical HJC-132 ZIP digest is documentary evidence, not source bytes. Twelve registry tests use synthetic 4x4 rational projectors only.

## Adversarial controls

The twelve tests exercise first admission, restart readback, replayed challenge, duplicate digest pair, stale pinned predecessor, changed source, changed certificate, corrupted retained rank, deleted retained history with externally pinned tip, modified predecessor, noninjective witness and failed replay followed by retry.

Run with PYTHONPATH set to research/shadows029:research/shadows030:research/shadows031 and use python -m unittest discover -s research/shadows031 -p test_*.py -v.

**HOLD:** original HJC-125 joint rank; independent external custody; real power-loss recovery.

**Next CONVERGENCE-032:** separately retained highwater and hard process-kill transaction replay, with strict external-custody HOLD.
