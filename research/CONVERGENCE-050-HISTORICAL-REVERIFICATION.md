# CONVERGENCE-050 — Full Historical Original-Source Reverification

## Purpose

CONVERGENCE-050 adds a **read-only complete-chain audit** above the 048 and 049 verification protocols. The retained 049 verdict and its SHA-256 commitment are **not accepted as proof in isolation**. Every historical ordinal must correspond to an independently SHA-256-pinned original-source catalog entry, whose original 047/048 administrator, highwater and provenance signatures are reverified, followed by exact original 049 custodian enrollment, signature and two network publication readbacks.

## Verification procedure

1. The operator supplies (never infers) the trusted retained CONVERGENCE-049 highwater, exact original-source catalog file digest, and **four separately pinned key fingerprints**: source administrator, highwater administrator, provenance authority and custodian. The catalog is canonical, bounded to 128 ordinals and lists all original source files, source byte pins, original HTTP(S) readback URLs and expected historical nonces.
2. The auditor opens the 049 SQLite ledger in read-only logical mode and runs the original 049 audit against the externally supplied highwater. It requires the original catalog cardinality to equal the entire retained ledger cardinality; missing or unlisted historical positions are refused.
3. For every ordinal, the auditor reconstructs the exact 048 result using the original signed 047 source/highwater administrator enrollments, original signed 046 predecessor, original 047 admission bytes, original provenance signature, and both pinned 047 publication URL readbacks.
4. It separately reconstructs the exact 049 custodian verdict by reading the exact original 048 file digest and enrolled 049 custodian key, verifying the original signed acknowledgment and fetching that acknowledgment from both original HTTP(S) publication URLs.
5. It requires the recomputed 048 bytes to match the 049 source reference, and requires the recomputed 049 verdict bytes to be **identical** to the retained ledger entry at that ordinal. It also checks every predecessor commitment and exact ordinal/nonce. Any missing, changed or competing original results in HOLD.
6. A complete, reproducible final audit receipt binds the historical catalog digest, complete per-ordinal recomputation commitments, and trusted terminal highwater. It remains `external_finality=HOLD`, `administrative_independence=UNVERIFIED`, `deployment=HOLD`.

## Qualification and security boundary

The 24-case test suite starts with real, independently signed **synthetic** 047 administrator attestations, a signed 046 highwater proof, signed 048 provenance, and signed 049 custodian acknowledgment. These signatures are all produced with locally generated, ephemeral Ed25519 test keys. The fixtures serve original admission and acknowledgment bytes through actual local HTTP GET requests. The tests then delete, alter or substitute original source files, signatures, historical catalog positions, signed 049 receipts, published URLs and retained ledger rows; the auditor must reject each break. Two correctly chained 049 successors are also covered.

Production readback uses HTTPS (TLS verification, SHA-256 pins, no redirects); plain HTTP is available only with explicit test-loopback override. The catalog is itself a separately pinned assertion, not independently governed external evidence. The original provenance source and custodian are still all under fixture control, and a GitHub Pages report is not a third-party custody checkpoint.

The auditor currently operates on bounded JSON lookup-function improvement evidence, not arbitrary model-training or self-modification evidence. It does not install software, change the model, approve its own improvements, or grant deployment. Real outside custodian control, independently retained archival highwater, actual HJC-125 original matrices and HJC-132 archive all remain **HOLD**.

## Test command

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive050 -p 'test_*.py' -v
```

## Next natural bound

**CONVERGENCE-051 — Independent Historical Archive Witness and External Source Key Provenance.** Require actual separately controlled enrollment and highwater evidence from outside the repository, and a durable operator-provided original-source catalog. When independent evidence cannot be verified, STOP on HOLD rather than self-certify.
