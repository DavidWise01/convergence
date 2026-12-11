# CONVERGENCE-053 — Cross-Domain Custodian Enrollment and Signed Highwater

## Core protocol

This stage extends the fully reverified CONVERGENCE-052 custody sequence by requiring a **separately pinned enrollment administrator** and **a second, differently keyed highwater custodian**. Every candidate qualification first re-executes 052, including the 051 archived original and its 050 historical chain, then checks that the exact 052 verdict is present in the retained 052 SQLite highwater at a caller-supplied trusted tip.

Next, the verifier checks an original canonical enrollment statement signed by the administrator's pinned Ed25519 key, binding the custodian ID, distinct claimed authority domain, custodian key SHA-256 and one-use enrollment challenge. The enrollment file must be identical to two pinned remote readbacks. A separately supplied canonical checkpoint signed by the enrolled custodian binds the exact requalified 052 verdict digest, retained 052 tip, 053 predecessor, ordinal, nonce and enrollment digest. The checkpoint must also agree byte-for-byte with its two pinned remote reads.

The module contains **no key generation or signing path**; tests sign documents using ephemeral fixture keys. A SQLite WAL/FULL append-only ledger verifies the retained successor's Ed25519 signature, exact predecessor, nonce uniqueness, signer pin and externally supplied expected current 053 highwater on every audit. Both enrollment and checkpoint are verification-only. Finality and deployment stay HOLD.

## What qualification means

The 20-focused-test suite uses the actual CONVERGENCE-052/051/050 regression fixtures, locally signing source and archive evidence and executing real loopback HTTP GETs for publication readback. This proves that forged signatures, missing original evidence, source highwater rollback, substituted keys, stale challenges, missing publication, deleted retained history, altered signatures and false finality claims are rejected under synthetic inputs. Two valid 053 successors are admitted through exact predecessor linkage.

Multiple URLs on the same test server, distinct signing keys controlled by one process, and self-declared administrator domains **do not** prove independent administration. Production relies on externally supplied pinned signing credentials and HTTPS with verified certificates, no redirects and bounded read size. Real outside identity, signed production enrollment, independent administration and actual externally retained highwater remain **HOLD**. HJC-125 original evidence and HJC-132 archived custody remain HOLD.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive053 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-054

Require out-of-band administrator identity provenance and exact proof that the separately administered highwater has survived an independent restart. Never convert local synthetic trust independence into a production custody claim.
