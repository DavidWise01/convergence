# BRACE v17 — Signed Recovery Original and Exact SQLite Snapshot

BRACE v17 adds an **Ed25519 authenticated, caller-pinned recovery original** above the v15 SQLite CAS and v16 separate-file recovery layer. It requires an out-of-band enrolled public key/fingerprint and a separately supplied expected original SHA-256, custodian identity, source tip, and challenge nonce. No signing key is generated or administered by production verifier.

The signed original is a canonical envelope containing an exact domain-separated statement with:
- named custodian;
- pinned v13 source highwater;
- retained v14 receipt tip;
- exact SQLite CAS version;
- SHA-256 of the **complete canonical SQLite snapshot**;
- freshness challenge nonce supplied by the caller.

The verifier reads the original file twice, checks exact byte equality and SHA-256 against the separately pinned digest, validates canonical field structure and Ed25519 signature, opens SQLite through a fresh subprocess, and checks version, retained tip, and full snapshot hash. Any changed bytes, stale pin, forged signature, wrong challenge, key substitution, or rollback enters HOLD.

## Trust boundary

The regression signer is a locally generated synthetic key, and the pin file is held on the same test host. A valid Ed25519 signature proves the holder of the corresponding private key signed the statement, **not** that an independently governed administrator controls that key or that the nonce was generated externally. No independent network endpoint or independently retained highwater was contacted.

- Signed original plus disk recovery qualification: subject to CI.
- Actual independent custody and administration: UNVERIFIED.
- Real physical power-loss and cross-host durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

## Next natural bound — BRACE v18

Require an independently authenticated service identity and fresh challenge issuance from a separate host, with signed original retained highwater and cross-host recovery. Do not promote independent custody based on a locally created signature.
