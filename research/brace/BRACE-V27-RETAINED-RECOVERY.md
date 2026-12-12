# BRACE v27 — Retained Signed Recovery Highwater and Cross-Session Comparison

BRACE v27 adds a separate signed highwater-retention layer above BRACE v26's three-role one-use recovery challenge registry. It requires a caller-pinned v26 ledger tip and two independently configured **model roles** (holder-a and holder-b), each with an externally provided Ed25519 public key/fingerprint, HTTPS hostname and operator name. Each signed original binds its holder identity, operator, exact v26 SQLite version, full canonical source snapshot digest, pinned v26 highwater, v27 epoch, immediate predecessor receipt and one-use challenge.

Every `reopen()` revalidates the complete v26 challenge/custody chain, reopens its actual SQLite source, and checks the current source snapshot before reading each historical retained original **twice**. The signed original's exact SHA-256, byte identity, canonical JSON, signer key, origin, source continuity and challenge uniqueness must all hold. A separate SQLite WAL/transactional CAS journal retains signed original URLs and digests with post-CAS exact readback. Restart requires a caller-pinned v27 receipt tip; local disk cannot select a trust root or new branch for itself. Competing admission attempts are fail-closed.

## Verification boundary

The two holder keys and HTTPS original responses in tests are generated inside the same test process; neither distinct hostnames nor distinct keys prove different operators or independently retained checkpoints. The tests use actual SQLite subprocess reads but **not** separate independently administered machines, power interruption, or independently operated external challenge endpoints. A live GitHub HTTPS report readback checks publication of this document only.

- Synthetic retained recovery protocol: subject to CI qualification.
- Independently administered holders: UNVERIFIED.
- Independently persisted off-host highwater: UNVERIFIED.
- Electrical power-loss durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

All errors stop at `{{ why? [[ d i d (( u stop )) ]] }}`; no alternate original, implicit re-enrollment, source rewrite or finality promotion.

## Next bound — BRACE v28
Collect live signed highwater originals under out-of-band custody, test cross-session readback across truly distinct hosts and independent operator enrollment, and prove independently retained highwater before any external finality transition.
