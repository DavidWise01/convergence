# CONVERGENCE-061 — Signed Custodian Enrollment and Competing-Checkpoint Reconciliation

## Protocol

CONVERGENCE-061 adds a separately pinned, signed custodian enrollment certificate and an original signed highwater checkpoint above CONVERGENCE-060. The verifier fully re-executes 060's original historical verification, then reads its retained ledger against an operator-supplied trusted highwater. It rejects an absent historical 060 original, deleted records, stale highwater and competing source readback.

The enrollment authority's independently supplied Ed25519 public-key pin must differ from both the original 060 custodian and the newly enrolled 061 witness. The enrollment certificate binds claimed administrator ID/domain, witness ID/domain, witness key fingerprint and challenge nonce. It is verified against its exact canonical original bytes and two allowlisted pinned HTTP(S) readbacks.

The separately signed highwater checkpoint binds the exact freshly requalified 060 receipt digest, retained 060 highwater, original 060 receipt SHA-256, enrollment SHA-256, challenge and ordinal. The original checkpoint must match two separate exact published-byte readbacks. A caller-supplied competing checkpoint is rejected if its original bytes or hash differ. This intentionally fails closed on any fork rather than selecting a branch by URL priority.

## Qualification

Twenty focused adversarial tests check actual synthetic signed original history back to 047, all source and witness key pins, administrator signatures, checkpoint signatures, missing originals and publication, altered data, stale trusted 060 tip, deleted history and conflicting signed checkpoint branches. One test accepts a byte-identical duplicate checkpoint and another refuses a separately signed, valid-format competing checkpoint naming a different tip. All sources and signer keys are locally generated fixtures, with loopback HTTP enabled only during tests.

This module **does not produce signatures or independently retained custody**. It is read-only and cannot execute, deploy, mutate model weights or promote finality. Distinct key fingerprints and two URLs do not prove independent organizations. The original HJC-125/HJC-132 record availability and real outside highwater remain **HOLD**.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive061 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-062

Preserve two separately governed original signed highwater chains and qualify one-use witness succession under competing externally retained checkpoints. Reject any missing original administrative or cryptographic custody rather than promoting synthetic fixtures into production finality.
