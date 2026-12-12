# BRACE v9 — Signed Administrative Epoch Succession

BRACE v9 adds a separate append-only epoch journal to the BRACE v1–v8 chain. A caller supplies an exact v8 source highwater, a source-verification callback, and two pinned Ed25519 public key fingerprints. The verifier cannot create or claim control of any private signing key.

Each signed epoch names its operator, ordinal, exact predecessor receipt SHA-256, one-use nonce, and pinned v8 source highwater. Its original signed envelope must be published at an immutable commit-addressed HTTPS URL, supplied with an out-of-band digest. The verifier double-reads the bytes and requires exact equality, original SHA-256 equality and valid Ed25519 verification.

On restart it audits every retained original against its remote bytes and signatures, the per-operator ordinal and predecessor, the cross-operator nonce register, and the caller's retained global tip. Any discrepancy stops with `{{ why? [[ d i d (( u stop )) ]] }}`. No automatic repair, rollback, or re-enrollment.

## Evidence boundary
All current v9 tests use synthetic locally controlled signing keys and a modeled fetch function. The verifier's sourceVerify callback is required to requalify v8; only a true external implementation would make that evidence meaningful. The test memory archive is not power-loss durable. No independent administrator has been authenticated or enrolled through this exercise.

The actual local `A:/brace-i-id.html` is not edited and no autonomous model modification occurs.

- Synthetic signed epoch qualification: subject to CI.
- Separate administrator control: UNVERIFIED.
- Independent durable custody: HOLD.
- External finality: HOLD.
- Deployment: HOLD.

## Next bound — BRACE v10
Prove source-origin administration through real independently controlled witness challenge endpoints and externally retained, authenticated highwater; check competing externally published histories before considering any relaxation of HOLD.
