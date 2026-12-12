# BRACE v24 — Authenticated Witness Service Enrollment Gate

BRACE v24 adds **signed service-enrollment originals** above the v23 cross-origin witness-checkpoint verifier. Every enrollment statement binds one witness role, named service operator, exact HTTPS hostname, witness signing public key and SHA-256 fingerprint, pinned source v22 tip and snapshot SHA, exact signed v23 checkpoint-original SHA, and an initial epoch with null predecessor. An independently supplied authority-root Ed25519 key signs each enrollment statement.

The verifier requires two distinct caller-pinned root keys and operator names, two different HTTPS origins, two expected enrollment URL/SHA pairs, and complete v23 configuration. On each reopen, it first requalifies the v23 source and any retained SQLite checkpoint records; it then reads each service enrollment original twice, checks identical original bytes, canonical JSON, exact SHA-256, root-key fingerprint, and Ed25519 signature. It refuses changed original bytes, mismatched keys, substituted hostname or operators, missing original, changed checkpoint digest, missing retained highwater, and rollback. No automatic credential enrollment, re-issuance, or recovery repair is permitted.

v24 does not create a new credential authority or bypass v23's SQLite CAS. Its `attest()` delegates to the v23 append-only transaction after service authorization, requiring exact retained highwater at restart.

## Qualification and evidence boundaries

Regression fixtures generate *both* root authority keys and witness signing keys in a single test process. HTTPS original bytes are modeled, while the v23 audit uses real SQLite subprocess transactions. **Root signatures authenticate the modeled key holders, not independence of their administration.** This is not a claim that two independently operated external services are connected. GitHub's live HTTPS qualification of this report demonstrates documentation publication only.

- Signed enrollment and cross-origin test suite: subject to GitHub Actions.
- Independently operated witness services: NOT VERIFIED.
- Independent highwater retention and power-cut durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Every mismatch is contained at `{{ why? [[ d i d (( u stop )) ]] }}`; the verifier does not promote a claim of independence from an operator string, hostname or signature alone.

## Next natural bound — BRACE v25

Add an explicit separately signed service-operator checkpoint with verifiable out-of-band enrollment/revocation evidence. Require real live signed originals and independent administration evidence from two actual custody operators before considering any promotion.
