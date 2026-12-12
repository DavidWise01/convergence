# BRACE v8 — Administrative Custody Evidence Gate

BRACE v8 extends v7's signed witness publication to **operator-authored custody provenance claims**, not an assertion that two administrators have actually been proven independent.

The verifier accepts two caller-enrolled operator slots with distinct pinned Ed25519 public keys and distinct immutable original publication URLs. Each claimed administrator signs a canonical, domain-separated statement binding its identity, a pinned v7 source tip, an exact source-checkpoint digest, a one-use nonce, ordinal 1, and an empty predecessor. The original signed statement plus signature is retrieved twice, requiring byte-for-byte equality, exact out-of-band SHA-256, and valid Ed25519 verification. Each accepted original is linked by an append-only v8 receipt, which is read back before acknowledgment. Every reopen re-reads and re-verifies retained signed originals and caller-pinned highwater. No witness private keys exist in the production verifier.

This is deliberately **one checkpoint per enrolled operator**: a later administrative succession requires an explicit fresh ordinal/previous checkpoint extension. A different operator name, signing key or URL is NOT proof of separate control. Both test keys are generated and controlled within one synthetic fixture, and all test URLs return modeled bytes.

## Required real evidence for any independence promotion

- Documented administrators with separately authenticated identities and signing-key custody outside the same operator's control.
- Independently published original signed challenge responses, corroborated through trustworthy channels separate from caller-supplied key names.
- Retained witness highwater in distinct actual custodial storage systems with independent fresh-read and authenticated succession.
- Cryptographically pinned source originals and complete v5–v7 requalification; a permissive `sourceVerify` callback does not supply those proofs.
- External review of common-control, collusion, and shared infrastructure assumptions.

## Safety and maturity

- local synthetically signed provenance checking: implemented and under CI qualification;
- real independent administrators: NOT ENROLLED;
- external durable highwater: NOT DEMONSTRATED;
- independently authenticated signing authority: UNVERIFIED;
- external finality: HOLD;
- autonomous self-modification: DISABLED;
- local `A:/brace-i-id.html`: UNCHANGED.

Any mismatch causes `{{ why? [[ d i d (( u stop )) ]] }}` and no automatic reset or retry.

## Next bound — BRACE v9

Authenticated original external witness challenge and independently retained epoch-to-epoch succession. A separate real administrative trust root must be supplied; it cannot be fabricated by synthetic testing.
