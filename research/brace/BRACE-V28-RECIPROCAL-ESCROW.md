# BRACE v28 — Reciprocal Cross-Origin Escrow of Retained Recovery

BRACE v28 preserves BRACE v1–v27 and adds reciprocal cryptographic escrow over the exact retained v27 recovery ledger. Two caller-enrolled escrow roles—escrow-a and escrow-b—sign separate immutable originals that name the same v27 highwater, SQLite version, full canonical snapshot SHA-256, exact v28 predecessor receipt, ordinal epoch, role-specific one-use nonce and the **other escrow key's fingerprint**.

Every `reopen()` requalifies the historical v27 source chain, reads the actual source SQLite database, fetches each escrow original twice from its pinned HTTPS origin, verifies byte identity, exact SHA-256, canonical JSON, Ed25519 signature, counterpart key fingerprint, source continuity, and nonce uniqueness. Receipts append to a **separate SQLite transactional CAS journal** that requires exact post-write readback and an independently supplied caller highwater for restart. A stale predecessor, inconsistent digest, substituted peer key, malformed signed original, missing source, competing write or unexpected branch causes fail-closed HOLD.

## Evidence boundary

Both escrow signing keys and their simulated HTTPS originals are created in the same regression process. Distinct hostnames and reciprocal key signatures **do not establish independent administration**, actual separate hosts, separately retained checkpoints, independent external challenge issuance, or power-loss durability. The live CI HTTPS check covers only the public report, not a real external escrow response.

- v28 regression protocol: subject to CI.
- Real independently administered escrow: UNVERIFIED.
- Actual off-host highwater retention: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Any mismatch stops at `{{ why? [[ d i d (( u stop )) ]] }}` without automatic repair.

## Next natural bound — BRACE v29

Require genuine separately administered escrow keys, real signed remote-original responses, evidence of independent custody operators, and independently observed cold-start recovery before considering finality.
