# BRACE v29 — Cold-Start Recovery with Challenge-Bound Reciprocal Escrow

BRACE v29 adds a cold-start recovery verifier above the original append-only v28 reciprocal escrow ledger. It requires a caller-pinned v28 receipt tip and complete upstream configuration; it requalifies historical v28 and v1–v27 evidence at each reopen. A fresh Ed25519 challenge issuer with a distinct enrolled public key and HTTPS hostname signs a statement naming the precise retained v28 tip, SQLite version, complete canonical snapshot SHA-256, epoch, predecessor and one-use nonce.

Both original escrow roots independently countersign response originals bound to that exact challenge original SHA-256, challenge nonce, issuer identity, source highwater, version, snapshot, epoch and predecessor. Each original is fetched twice at a host-allowlisted HTTPS origin and is checked for byte identity, caller-pinned SHA-256, canonical JSON, signing-key fingerprint and Ed25519 signature. Historical challenge nonces may be consumed only once. The v29 append-only SQLite CAS journal rejects rollback, competing admissions, conflicting originals, stale snapshots and unpinned cold-start restoration. Every acknowledged CAS is read back byte-for-byte.

The new tests synthesize all role keys, original-byte HTTPS adapters and interruptions via reconstruction of verifier objects in one process. This demonstrates protocol refusal, not actual independent administration, cross-host cold restart, real network challenge freshness or off-host custody. The GitHub HTTPS report check proves only this report's immutable publication.

- v29 regression: subject to CI.
- Independently administered issuer and escrow roles: UNVERIFIED.
- Real cross-host cold-start recovery: UNVERIFIED.
- Physical power-loss durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

On error, fail closed at `{{ why? [[ d i d (( u stop )) ]] }}` without alternate-branch promotion.

## Next natural bound — BRACE v30

Implement separately operated external custody services with verifiable administrator enrollment and independently retained, signed highwater. Test real cross-host recovery after process interruption and actual TLS publication before considering any independent finality.
