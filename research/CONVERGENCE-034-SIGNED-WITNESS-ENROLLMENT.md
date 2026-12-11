# CONVERGENCE-034 — Pinned Ed25519 Witness Enrollment and Signed ACK Readback

**Evidence boundary:** The witness signer and coordinator operate under one simulated local administrative domain. Ed25519 signatures authenticate a known public key, but do NOT establish independently governed third-party custody or original historical HJC-125 reconstruction.

## Protocol

- A witness Ed25519 keypair is supplied at runtime. Only the 32-byte **public key** and its independently trusted SHA-256 pin belong in the verifier context. Never commit private keys or let a signer silently choose the identity trusted by the verifier.
- An existing exact CONVERGENCE-033 local and witness receipt must be read and verified against its original retained local source, predecessor and SHA digests.
- Construct a domain-separated statement binding ordinal, nonce, original local tip, request digest, witness ACK tip, ACK bytes digest, and enrolled witness public-key digest.
- Retain the complete Ed25519 signature and statement bytes in a separate WAL/FULL SQLite receipt store under a one-use ordinal, nonce and request digest.
- On interruption after signing but before the local copy, reopen the signed receipt, re-verify the Ed25519 signature against the pinned public key and **copy the exact original bytes**. Do not issue a second signature or replace the old record.
- A separate local copy uses a temporary file, file fsync, atomic replace, and directory fsync.

## Tests

Fourteen controls use ephemeral locally generated test keys and synthetic 4x4 source projections. Checks: successful signature; mismatched private signing identity; incorrect pinned public key; process exit after signed retention; exact interrupted recovery; process exit after local copy; duplicate signing; witness signed receipt byte tampering; signature forgery despite updating the stored SHA-256; local ACK tampering; reconciliation without original signature; repeated reconciliation; changed source request binding; and deleted original 033 witness receipt.

Run after installing **cryptography >= 46, < 47**:

PYTHONPATH=research/shadows029:research/shadows030:research/shadows031:research/shadows032:research/shadows033:research/shadows034 python -m unittest discover -s research/shadows034 -p 'test_*.py' -v

The signer is still a local test process and its key custody is not independently governed. Real hardware power loss, independent domain enrollment, signed witness succession, actual original HJC-132 archive and six HJC-125 matrices are all **HOLD** or **UNTESTED** as applicable.

## Next bound

CONVERGENCE-035: independent pinned public-key enrollment, competing successor keys, durable one-use key rotation, and refusal of ACKs signed by revoked keys. All external trust claims remain HOLD until a separate controlled witness participates.
