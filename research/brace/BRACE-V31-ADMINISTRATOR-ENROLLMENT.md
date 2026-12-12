# BRACE v31 — Administrator Root Enrollment and Exact v30 Custody Recovery

BRACE v31 introduces two distinct, caller-pinned administrator Ed25519 roots that sign exact custody enrollment records above the verified BRACE v30 journal. Each signed statement binds the administrator identity, custody operator, HTTPS hostname, witness public key/fingerprint, retained v30 highwater, exact SQLite source version and full canonical SHA-256 snapshot, sequence epoch, immediately preceding v31 receipt and one-use challenge.

On every `reopen()`, the verifier requalifies the complete v30 history, compares the retained v30 SQLite snapshot against its independently supplied highwater, then fetches every v31 signed administrator original twice via its role-specific readback adapter. It checks exact original SHA-256, identical bytes, canonical envelope, Ed25519 signature, pinned administrator root and all enrolled custody fields. A separate append-only SQLite CAS ledger preserves signed-original hashes and requires read-after-write verification. A nonempty journal cannot be reopened without its caller-supplied highwater.

The adversarial tests exercise substituted administrator identities or keys, wrong custodian keys/fingerprints, source rollback, stale predecessor, repeated nonce, forged originals and competing CAS writers.

## Trust and finality boundaries

**No real independently administered authority has been connected.** The fixture generates both administrator root private keys and the custody signer private keys in the same process. Different names, hosts, keys, and transport adapters are not evidence that their operators are independent. Actual cross-host TLS response reads, off-host retention, administrator authorization and physical power-failure survival are NOT VERIFIED. GitHub's live immutable HTTPS readback covers documentation bytes only.

- v31 synthetic enrollment qualification: subject to CI.
- Independent administrator authority: UNVERIFIED.
- Genuine off-host retained highwater: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Existing `A:/brace-i-id.html`: UNCHANGED.

Any failure stops at `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next natural bound — BRACE v32

Verify real independently hosted administrator original statements and independently retained highwater across cold restarts, with actual out-of-band administrator enrollment evidence. Continue to HOLD external finality until this is substantiated.
