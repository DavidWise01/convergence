# BRACE v52 — Dual External Highwater Corroboration

BRACE v52 adds `corroborateHighwaterV52`: a read-only comparison of a caller-pinned local v51 challenge ledger against two individually SHA-256-pinned, Ed25519-signed HTTPS originals. Each source is fetched twice and checked for exact bytes, signature, identity, registry highwater, local tip/count and fresh caller challenge.

Local readback is performed through `sqlite_durable_v51.py read`, with the caller supplying the trusted previous tip. Test-only injected transport and local-readback adapters require explicit opt-in and are marked synthetic. Two signed receipts do not demonstrate the sources were administered independently.

## Qualification
- Verifier and 12 new adversarial test cases: COMMITTED; GitHub CI PENDING.
- The v51 and v43–v50 prerequisite workflows must be qualified separately.
- Live externally administered originals: NOT ENROLLED.
- Independent administration and off-host retention: UNVERIFIED.
- Physical cold restart: UNVERIFIED.
- External finality: HOLD.

## Next boundary
BRACE v53 must require independently retained source custody metadata and independently witnessed restart evidence, without treating author-submitted signed claims as proof of independent operator control.

Hegemonic. Diodic. Temporal.
