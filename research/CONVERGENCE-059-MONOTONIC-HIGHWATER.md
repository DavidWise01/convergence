# CONVERGENCE-059 — Enrolled Monotonic Witness and Retained Highwater

## Objective and protocol

CONVERGENCE-059 builds a separately signed witness enrollment and one-use, monotonically chained signed checkpoint above the exact original CONVERGENCE-058 four-boundary recovery qualification. The operator supplies pinned authority and witness public keys, signed enrollment, signed highwater original, original source digests and exact expected predecessor. The verifier contains **no signing or production key-generation code**.

First, the validator reruns the original 058 verifier, which reconstructs 057 and signed historical 055 source custody, and reads the original remote bytes. It then requires an **independently supplied** SHA-256 fingerprint for the enrollment authority key, distinct from both the 058 source witness and the newly enrolled 059 witness. A domain-separated enrollment document, signed by the administrator key, binds witness ID, witness claimed domain, enrollment nonce and original public-key SHA. The original canonical signed enrollment must match its SHA-256 file pin and two exact allowlisted HTTP(S) readbacks.

Next, a signed highwater checkpoint from the enrolled witness binds the original requalified 058 digest, original signed 058 SHA-256, recovered highwater, exact 059 predecessor, ordinal, one-use nonce and enrollment SHA-256. Its signed original must likewise match a SHA-256-pinned file and two exact HTTP(S) readbacks. Execution and finality promotion are prohibited by signed scope and verified fields.

A SQLite WAL/FULL hash-chained ledger only appends fully qualified signed 059 checkpoints. Every admission requires a separately retained expected trusted tip, exact next ordinal and a fresh nonce; retained audit re-verifies all signed witness commitments. Deletion, rollback, competing predecessor or substituted signer is refused when checked against the operator's original highwater.

## Qualification

The 22 focused adversarial tests use authentic **synthetic** original signed 047–058 fixtures, real loopback HTTP, and two distinct locally generated 059 signing keys. They verify original signed 058 evidence, enrolled authority signature, 059 witness signature, pin and identity substitution, stale nonce/predecessor refusal, missing signed originals, missing and duplicate publication, durable cross-session replay rejection, erased history, retained signature forgery, two valid monotonic successors and prohibition of false external finality.

## Limits

Two keys held by the same test process and distinct claimed domains do not demonstrate independent governance or authentic legal authority. In CI, all signing keys and HTTP origins remain synthetic and locally controlled. This implementation tests **logical signed ancestry monotonicity with caller-pinned highwater**; without a separately held trusted tip it cannot prove real-world rollback resistance. Production remote retrieval requires HTTPS, TLS validation, exact SHA-256 and no redirects; local HTTP is enabled only in tests.

Independent custody `UNVERIFIED`; external finality `HOLD`; deployment `HOLD`. Actual HJC-125/HJC-132 original evidence, power-loss durability, independently administered signing keys and physically separate highwater are not verified.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive059 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-060

Require an externally administered enrollment source and an actual second institutional custodian retaining monotonic highwater across sessions. Reject missing independent origin rather than interpreting synthetic signature and URL diversity as external finality.
