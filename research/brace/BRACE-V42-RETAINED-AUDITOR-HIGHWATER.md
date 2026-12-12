# BRACE v42 — Restart-Readable Retained Auditor Highwater

BRACE v42 binds BRACE v41 auditor-signed succession to the established BRACE v15 transactional SQLite WAL + synchronous=FULL compare-and-swap store. **Every consume re-verifies its caller-supplied signed v41 source**, and every reopen requires an independently provided trusted SQLite ledger tip. A missing, stale, conflicting or altered ledger tip causes HOLD.

On admission, v42 accepts only a fully qualified upstream signed successor that matches the caller's exact retained tip, immediate predecessor, ordered next epoch and two source original SHA-256 pins. The new BRACE receipt is appended to the existing hash chain under atomic SQLite compare-and-swap. Two writers racing against a single version cannot both receive a successful acknowledgment; retries require new readback and requalification. Previous receipts cannot be overwritten or silently rolled back relative to the independently retained caller pin. Fresh process readbacks reconstruct and verify the entire receipt hash chain.

The first epoch (2) requires a v41-verified, independently pinned source predecessor; subsequent epochs require a direct pointer to the last **local retained ledger receipt** and exact increment by one. These are deliberately different layers: the external source predecessor's authenticity comes from the v41 signature, while local continuation is enforced by the SQLite chain. A changed historical snapshot, stale epoch, duplicate receipt or missing source causes `{{ why? [[ d i d (( u stop )) ]] }}` HOLD.

**Limitations:** SQLite WAL + synchronous=FULL and fresh-process readback demonstrate an implementation durability protocol, but no electrical power interruption, physically separate host, real external administrator, independently retained off-host witness, or externally audited recovery has been demonstrated. A caller-pinned local hash is not proof of off-host retention. Test code explicitly injects an upstream v41 verifier under a test-only opt-in; production defaults to the real v41 verifier and rejects injected substitutes without opt-in.

- Regression: 13 new durable/CAS/adversarial tests, full historic v1-v42 CI pending.
- Local test SQLite durable receipt readback: subject to CI.
- Independent external custody and physical restart: UNVERIFIED.
- External finality: HOLD.
- Automatic code rewriting: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

## Next evidence boundary

Require a real externally controlled signed v41 successor, separately pinned original SHA/public root and off-host highwater, followed by a witnessed physical cold-start readback. Do not promote locally persisted or synthetic receipts to independent custody finality.
