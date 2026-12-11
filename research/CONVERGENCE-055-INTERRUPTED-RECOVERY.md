# CONVERGENCE-055 — Interrupted Original-Recovery Reconciliation

## Scope

CONVERGENCE-055 introduces a verification-only reconciliation gate above CONVERGENCE-054. The 055 verifier reconstructs the complete 054 original receipt, its signed administrator-identity provenance, and the 053–050 historical chain. It then requires the exact previously retained 054 ledger highwater and verifies an additional separately pinned Ed25519 witness signature over the recovery receipt and a one-use 055 predecessor.

## Exact recovery contract

1. Read every historical original through the 054 verifier, including the earlier signed enrollment, remote original publication and external highwater evidence. Verify the caller-supplied 054 highwater in the retained 054 SQLite ledger; demand the exact freshly reconstructed 054 verdict is already present in the retained ledger.
2. Close and reopen the 054 database and verify the same trusted retained tip. This is an independent connection/readback, not a distinct institutional witness.
3. Read the canonical original 054 signed recovery receipt against the separately supplied SHA-256 byte pin. Demand original-byte and signature continuity.
4. Read the original canonical 055 signed reconciliation receipt, verifying an Ed25519 signature from a distinct, independently pinned reconciliation public key. The signed statement binds exact 054 original byte digest, canonical requalified 054 proof digest, original retained 054 tip, predecessor 055 tip, ordinal, one-use nonce and distinct recovery/reconciliation key fingerprints. Scope is `RECOVERY_READBACK_ONLY`; `execute=false`; `external_finality=HOLD`.
5. Fetch the original signed 055 receipt from two pinned allowlisted HTTP(S) URLs and demand identical original bytes. Redirected, missing or substituted publications return HOLD.
6. Admit only exact verified evidence into a SQLite WAL/FULL one-use predecessor ledger, requiring the operator-supplied retained highwater. On every audit reverify all retained signatures, original records and commitments. Missing history, rollback, reuse and competing branches are refused.

## Interruption experiment

The 22-case adversarial suite contains a true process-level interruption test. A Python child process commits its evidence to the SQLite ledger, writes the expected trusted tip, then invokes `os._exit(0)`, deliberately bypassing graceful destructor/connection shutdown. A **separate parent process connection** subsequently reopens the ledger, compares the externally passed expected tip and rejects replay. This qualifies process-exit persistence after a committed SQLite transaction. It does **not** test a power outage during commit, failed fsync, filesystem/hardware durability, independent custody or an interrupted uncommitted transaction.

The remaining cases test valid original readbacks, missing/modified 054 and 055 originals, source key substitution, forged signatures, stale predecessor/nonce, missing/redirected/competing remote bytes, altered retained signatures, erased history against a trusted highwater, two valid successors and forbidden execution.

## Evidence boundary

All archive identities and source publications in CI are locally controlled synthetic fixtures; their key separation and several local URLs are not evidence of independent physical custody. The production verifier has no signing-key generation or automatic deployment action. Original HJC-125 matrices, HJC-132 archive and independent live external highwater custody remain **HOLD**.

## Qualification command

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive055 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-056

Test an interrupted **in-flight** transaction and durable rollback to the last fully committed external highwater. Use a genuinely separate custody-controlled witness and original source readback before any independent finality promotion; absent real external custody, STOP on HOLD.
