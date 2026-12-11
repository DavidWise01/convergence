# CONVERGENCE-063 — Dual-Custodian Cross-Session Challenge Consumption

## Protocol

CONVERGENCE-063 extends CONVERGENCE-062 with **two separately retained signed consumption originals** and **two distinct SQLite WAL/FULL witness journals**. The original 062 dual-custodian proof is fully requalified from both 061 sources (and their historical ancestors); it must be present exactly in the retained 062 archive at a caller-supplied trusted tip. The verifier closes and reopens the original archive before admitting cross-session reconciliation.

Each custodian's signed consumption original binds the exact SHA-256 of the 062 proof, the retained 062 highwater, its own role (A or B), its own one-use nonce, ordinal, exact predecessor in its **own** journal, and the key fingerprints for itself and the peer. Role A and B use distinct Ed25519 keys retained from the original 062 custodian enrollments. Each original is verified against a separately pinned file SHA-256 and two allowlisted network publication readbacks. Only the test fixtures may sign these originals; the production verifier does not generate keys or signatures.

Each witness maintains its **own** SQLite WAL/FULL hash-chained ledger, unique nonce constraint, signed-receipt validation and required externally supplied expected highwater. A consumption is append-only and rejects stale predecessor, duplicate nonce and tampered historical signatures. The combined read-only verifier checks that **both** journal records exist at the same ordinal, match the exact originally published signed receipt bytes, and survive a second, separate opened connection against each of the two caller-pinned highwaters.

Crucially, there is **no claim of an atomic distributed transaction** across the two witness databases. A partial acknowledgment in only one journal is a HOLD until both valid originals are present. The verifier never fabricates the missing original, rewrites the other journal, auto-retries an absent signer or promotes finality.

## Qualification

Seventeen adversarial tests build synthetic 047–062 signed history, two distinct locally controlled signer identities, real localhost HTTP published originals and two separate SQLite databases. They test valid dual consumption, missing A or B, deleted 062 archive, stale 062 highwater, signature forgery by either custodian, missing publication, missing or changed signed originals, duplicate publication URL, cross-session replay refusal, truncated journal, changed retained signature, duplicate journal paths and two valid sequential consumption receipts.

Neither having two SQLite database paths nor two signing identities proves externally independent governance, physical separation, power-loss safety or authentic organizational custody. Both are controlled by the test process. Original production HJC-125/HJC-132 records and real independently governed custody still remain HOLD. External finality and deployment remain HOLD, autonomous self-modification disabled.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive063 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-064

Make explicit cross-domain synchronization and bilateral one-use receipt recovery after interruption. Introduce actual externally administered signing identities and durable separately retained highwater or remain HOLD. A signed fixture is not an independently operated custodian.
