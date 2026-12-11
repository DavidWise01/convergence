# CONVERGENCE-047 — Cross-Administrator Enrollment and Persistent Highwater

## Objective

Build a verification gate for independently enrolled source and highwater witnesses. Unlike a check against two arbitrary public-key labels, this stage requires **two separately pinned administrator Ed25519 public keys** to sign distinct canonical witness-enrollment statements. Its evidence is a *cryptographic protocol simulation*, not proof of separately administered institutions.

The source administrator and highwater administrator must have different public keys, administrator IDs and authority-domain labels; the source and highwater witness identities and public keys must differ as well. Each canonical enrollment attests its own role, witness public-key SHA-256, administrator ID, authority-domain label, one-use challenge, ENROLL_ONLY scope, execution=false and finality=HOLD. The verifier checks both full Ed25519 signatures against independently supplied administrator trust-anchor fingerprints.

The original CONVERGENCE-046 signed highwater proof must then bind exact source-witness identity, highwater-witness identity, highwater witness key, source receipt SHA-256, comparison SHA-256 and the caller-provided expected predecessor. Its Ed25519 highwater signature is reverified before the cross-administrator admission is accepted.

A SQLite WAL/FULL append-only registry retains only cryptographically qualified admissions and checks nonce uniqueness, ordinal continuity, complete canonical record commitments, both administrator fingerprints, highwater signer identity and caller-pinned registry tip. Original signatures and full enrollment bytes are verified **at ingestion** but are not embedded in the local registry for full historical re-verification; the original attestation files must be preserved separately. The 046 signed highwater predecessor and the 047 local registry tip are distinct custody chains, and neither is proof that the other was externally retained.

## Evidence boundaries

- A CI test that generates two signing keys is **not independently governed custody**, even if the keys and authority labels differ.
- This stage has no network-based administrator identity verification, HSM provenance, external government/organizational attestation, or separately administered nonce registry.
- Reconstructed 046-shaped test evidence does not prove an actual historical signed source or an externally witnessed highwater. Previous CONVERGENCE-046/045 verification remains a prerequisite in production.
- No private signing keys are generated in the production verifier. No automatic self-improvement deployment or source rewriting occurs.
- Independent witness governance, independent finality, original HJC-125 matrices and HJC-132 archive remain HOLD.

## Verification

The 22-case Python regression suite verifies source/highwater administrator signatures, pinned keys, original highwater binding, separation, tampering, changed trust anchors, stale predecessors, replay, persistent succession and rejection of false finality claims.

GitHub Actions tests the suite on Python 3.12 and 3.13 and retrieves this report by live pinned GitHub HTTPS from the immutable commit.

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive047 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-048

Require **real out-of-band administrator trust-anchor provenance and an independently controlled nonce/highwater store**. Refuse independence claims unless that custody is observed, signed and read back against the exact original. Continue all reversible proposal-only improvements without autonomous deployment.
