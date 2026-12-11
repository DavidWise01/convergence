# CONVERGENCE-037 — Independently Pinned Witness Enrollment and Source Receipt

## Objective

Prepare a *verification-only* admission boundary for an acknowledgment from a separately enrolled witness. This module does NOT issue signatures or generate an enrollment key. The trust anchor must be the separately supplied exact SHA-256 of an enrollment document, not a self-proclaimed witness identity.

The 037 source readback requires exact independently pinned bytes for: enrollment, signed receipt, mathematical source and its certificate. The domain-separated Ed25519 statement binds witness identity, authority domain label, one-use nonce, exact source and certificate SHA-256 values, prior signed key-authority highwater and exact checkpoint highwater. It rejects altered public keys, substituted signers, changed sources, changed certificates, wrong domains, stale checkpoint and authority references, altered receipts and replay of a receipt at a different nonce.

The verifier returns PINNED_WITNESS_SIGNATURE_VALID on cryptographically matching input. It always declares independent_domain_control=UNVERIFIED and external_finality=HOLD; these cannot be promoted by an environment variable or simply by passing a local unit test.

## Evidence boundaries

- Enrollment filename or declared authority domain is not evidence of actual external institutional control.
- The source and certificate must themselves be independently verified by CONVERGENCE-030. 037 checks their byte identities and signed binding only, not their mathematical content.
- Receipt acceptance requires a trusted enrollment pin, receipt pin and current source/authority/checkpoint pin from an external trust channel. If the same person can rewrite all files and all pins, this does not supply independent custody.
- A signed statement at one nonce is not by itself a durable *global* replay registry. The existing local/033–036 one-use and predecessor tests provide protocol components, but real independent witness uniqueness cannot be asserted until the external custodian verifies and durably retains nonces.
- The 18 tests use a fresh ephemeral signing key controlled by a single local Python test process. This is **simulated**, not independent third-party participation.

## Qualification

Set PYTHONPATH=research/shadows037, install cryptography>=46,<47, and run:

python -m unittest discover -s research/shadows037 -p 'test_*.py' -v

To inspect real historical receipts when present:

python research/shadows037/enrollment037.py ENROLL.json ENROLL_SHA RECEIPT.json RECEIPT_SHA SOURCE SOURCE_SHA CERT CERT_SHA AUTHORITY_TIP CHECKPOINT_TIP NONCE

The historical HJC-132 archive and original HJC-125 six rank-29 matrices remain unavailable. Their joint reconstruction rank is therefore HOLD. Physical power-loss durability is not established.

## Next natural bound — CONVERGENCE-038

A separately governed witness issuing and retaining its own nonce and signed highwater acknowledgment; use actual independent publication readback before changing any external-finality HOLD status.
