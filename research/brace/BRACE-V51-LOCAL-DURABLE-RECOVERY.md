# BRACE v51 — Local Durable One-Use Challenge Recovery

## Implemented boundary
`sqlite_durable_v51.py` provides a **local** SQLite receipts database. It uses `BEGIN IMMEDIATE`, a unique nonce constraint, a canonical SHA-256 predecessor chain, `PRAGMA synchronous=FULL`, `journal_mode=DELETE`, and a separately opened post-commit readback. Every read requires a caller-retained trusted chain tip.

`test_sqlite_durable_v51.py` runs operations in separate Python interpreter processes and exercises exact replay, stale caller pin, altered or deleted records, missing database, duplicate concurrent admission, two-step succession, overwriting prevention, invalid nonce/tip, and an unsupported operation.

Local execution before Git publication: **12 of 12 tests passed** on the tested implementation. This does not replace GitHub CI qualification on the published commits.

## Explicit nonclaims
- Genuine independent custodians: UNVERIFIED.
- Physical power failure or unplugged storage recovery: UNVERIFIED.
- Off-host retention and separately pinned highwater: UNVERIFIED.
- Hardware fsync semantics and cross-device durability: NOT TESTED.
- External finality: HOLD.

SQLite full sync and distinct interpreter processes are not a substitute for independent physical witnesses. v51 is a local candidate prerequisite only. Keep all v43–v50 CI prerequisites in HOLD until their jobs actually succeed. Never promote a queued workflow to PASS.

## Next boundary
BRACE v52 should add an external read-only corroboration fixture with two separately administered *real* hosts, authenticated immutable receipt origins, exact independent highwater and cold-restart ceremony evidence. Continue refusing external finality without actual external originals.

Hegemonic. Diodic. Temporal.
