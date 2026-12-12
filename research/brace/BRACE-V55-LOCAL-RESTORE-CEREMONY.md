# BRACE v55 — Local Snapshot Restoration and Replay Rejection

## Executable boundary
`brace_local_ceremony_v55.py` separates backup creation and recovery into independent interpreter invocations. The source ledger is read against an independently provided caller tip/count with the v51 worker before backup. The backup is created exclusively, file-synced, and checked against exact source SHA-256. Recovery requires a caller-pinned backup digest and unique destination; after copying, a fresh interpreter validates the trusted tip/count and attempts to reuse a previously consumed nonce. Successful recovery requires explicit replay rejection, identical recovered SHA-256, and an unchanged trusted tip after the rejected attempt.

The 12 adversarial tests cover correct recovery, wrong pins, wrong count, preexisting destinations, backup tampering, missing sources, incorrect replay nonce, invalid manifest fields, and overwrite attempts.

## Evidence limits
- Implementation and tests: COMMITTED, source-level only.
- Local test execution in this turn: NOT VERIFIED (runtime direct raw-source fetch failed due to DNS).
- GitHub Actions Python 3.12/3.13: PENDING until observed.
- Process-separated copying on one host: implemented; NOT a hardware power loss.
- Genuine independent external custodians: UNVERIFIED.
- Real off-host storage: UNVERIFIED.
- Physical cold-start and power-failure recovery: UNVERIFIED.
- External finality: HOLD.

A valid process-recovery test is a prerequisite, not a substitute for physical recovery attestation or independent custody. Stop rather than upgrading any queued job to PASS.

## Next
v56 should require independent evidence bundles and an externally performed physical restart ceremony before claiming physical power-loss qualification. A human or independently controlled service must attest to authority and externally retained digest pins.

Hegemonic. Diodic. Temporal.
