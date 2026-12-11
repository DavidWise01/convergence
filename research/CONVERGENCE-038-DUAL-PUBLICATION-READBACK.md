# CONVERGENCE-038 — Dual Publication Readback and Retained Consumption

## Purpose

Consume two separately pinned publication snapshots of the exact original CONVERGENCE-037 signed source/checkpoint receipt, and preserve a local one-use consumption chain. A signed, pinned, consistent publication is not automatically independent finality.

## Proof pipeline

The source and certificate bytes, witness enrollment bytes, and original signed receipt bytes must match their independently trusted SHA-256 pins. CONVERGENCE-037 verifies the exact Ed25519 witness statement, including source, certificate, nonce, authority highwater, checkpoint highwater, and enrolled public key.

Each readback snapshot contains a declared origin label, exact receipt SHA-256, and hex encoding of the observed receipt bytes. The CONVERGENCE-038 gate requires separately pinned snapshots, distinct labels and file locations, and **byte-for-byte agreement** across both readbacks and the original signed receipt. Any missing, substituted, conflicting, or noncanonical snapshot returns HOLD.

A SQLite WAL/FULL consumption registry records a canonical per-ordinal commitment to the receipt hash, both publication snapshot hashes, nonce and previous tip. A newly accepted consumption must be checked against the separately supplied previous tip. Replayed nonce, tampered local record, competing tip and deletion/rollback against a retained external highwater pin are rejected.

## Limits and unproven assumptions

- Two different labels are **not proof** of two independent domains. The tool accepts bytes supplied as local files; it does not retrieve from remote publication sources or establish that the underlying domains were separately governed.
- A user-controlled collection of pins or two mirrors under one operator does not create independent custody.
- The local one-use consumption ledger is not a substitute for a nonce registry retained by a genuinely independent witness.
- Even an authentic signed receipt and two matching publication bytes do not establish that the underlying scientific certificate describes the historical HJC-125 source. The source identity and mathematical verification remain separate boundaries.
- The original six HJC-125 matrices and frozen HJC-132 archive are still unavailable. Original reconstruction and independent external finality remain HOLD.

## Test coverage

18 synthetic regression controls: matching dual readbacks; duplicate origin labels; absent snapshot; stale snapshot pin; conflicting publication; noncanonical snapshot; forged receipt digest; original receipt mutation; source mutation; stale authority tip; invalid Ed25519 signature; first retained consumption; cross-session nonce replay; stale consumption highwater; deleted history; tampered receipt commitment; unqualified consumption; and second append with retained predecessor.

Run with cryptography installed and PYTHONPATH=research/shadows037:research/shadows038:

```sh
python -m unittest discover -s research/shadows038 -p 'test_*.py' -v
```

**Next CONVERGENCE-039:** add actual network-source independently retrieved publication evidence and separately governed witness highwater, not merely different declared origin labels.
