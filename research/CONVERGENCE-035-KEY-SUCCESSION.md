# CONVERGENCE-035 — Dual-Signed Witness-Key Succession and Revocation

CONVERGENCE-035 adds a **locally simulated Ed25519 key-rotation registry**, preserving original historical key identity while denying old keys authority to issue new receipts.

## Mathematics and security contract

Let K_0 be the enrolled 32-byte Ed25519 public key and h_0=SHA256(domain, K_0). For epoch i+1, a canonical domain-separated rotation document binds the ordinal, unique nonce, prior public key, successor public key and h_i.

Both signatures are required on **the same exact document**:

- Former key signs to authorize the succession.
- Proposed successor signs to prove possession of the successor private key.

The resulting immutable receipt h_(i+1) commits to both signatures and all rotation fields. The SQLite WAL/FULL registry enforces one record per epoch, one-use nonces, original enrollment, continuity and full-chain signature replay. The caller must supply a separately trusted expected chain tip for any rotation and for highwater-sensitive receipt verification.

For new receipts, only the current epoch key is authorized. Previously signed receipts may be verified at their exact historical epoch; such verification does not grant the revoked key permission to sign new receipts. Multiple rotations retain a complete key history.

## Regression coverage

18 locally generated temporary-key tests cover: enrolled genesis; dual-signature rotation; restart readback; revoked-key rejection; legitimate historical signature; new-key receipt; substituted former signer; substituted successor signer; stale checkpoint; competing successor; replayed rotation; altered retained signature; deleted history against pinned tip; genesis identity substitution; forged historical signature; two consecutive rotations; failed rotation retry without nonce consumption; and symlinked database rejection.

Run:

```sh
PYTHONPATH=research/shadows035 python -m unittest discover -s research/shadows035 -p 'test_*.py' -v
```

Requires the cryptography package (Ed25519). Test private keys are generated in memory and **not** written to GitHub.

## Evidence limitations

This work verifies signature algebra and local succession behavior only. A hash chain can be reconstructed by a fully privileged adversary if the external expected tip is also replaced. The test keypairs are controlled by the same process; **no third-party witness identity, external custody, or external finality is established**. Hardware power-loss persistence is not tested. Original HJC-125 matrices and HJC-132 historical archive remain unavailable, so original joint reconstruction remains **HOLD**.

## Next natural bound — CONVERGENCE-036

Cross-session signed epoch/highwater pin, cross-key request rejection and external witness enrollment requiring a separately governed public-key commitment.
