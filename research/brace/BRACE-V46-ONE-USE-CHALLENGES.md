# BRACE v46 — Atomic, Durable One-Use Challenge Consumption

BRACE v46 extends the BRACE v45 signed cross-host highwater verifier with a **separate SQLite WAL + synchronous=FULL consumed-challenge registry**. The signed v45 sources and the v44/v43 historical chain must verify before any challenge is admitted. A single `BEGIN IMMEDIATE` transaction checks and consumes the two distinct issuer challenges atomically: either **both** are consumed or **neither** is. Challenge hashes are unique across every previously accepted role, and the registry has a SHA-256-linked, sequential retained history.

## Admission contract

Call `consumeSignedChallengesV46` with `registryPath`, `expectedRegistryTip`, and `sourceConfig`. `sourceConfig` must contain actual independently supplied BRACE v45 public pins, source originals, immutable local highwater, and signed challenger strings. In production, source verification uses the complete `verifySignedRetainedOriginsV45` and **cannot be replaced by a mock** without a specific `allowInjectedVerifier:true` opt-in used by tests.

The caller must retain the consumed registry tip **outside the SQLite file** and supply it with every new invocation. `expectedRegistryTip:null` is only valid for initial creation of an empty registry. After a successful commit, a missing, mismatched or stale caller tip causes HOLD. A proper next transaction requires the exact previously acknowledged tip. This protects against local rollback relative to a genuinely preserved caller pin, not if an attacker can rewrite **both** the database and every caller-held pin.

The registry journals hashes of the two challenges (not their plaintext), the exact source-pin digest, the predecessor registry tip and a monotonically increasing sequence. It verifies the entire existing journal inside the admission transaction and refuses gaps, forks, duplicate challenge hashes, bad digests, replay, a missing predecessor or failed upstream signatures. A per-invocation compare-and-swap of the caller tip and SQLite `BEGIN IMMEDIATE` serializes competing admissions. `PRAGMA synchronous=FULL` and WAL provide an implementation durability protocol, **not an actual demonstrated electrical power-loss survival test**.

## Exact refusal behavior

Malformed or missing source pins, non-successful upstream signature verification, a reused challenge from either issuer, two identical challenges, stale expected registry tip, corrupted journal, over-capacity ledger, missing Python worker, failed SQLite commit or worker failure stops at `{{ why? [[ d i d (( u stop )) ]] }}`. No source is acknowledged until the transaction commits.

The 15 new tests exercise genesis admission, fresh-process replay rejection, rollback pins, two successive admissions, cross-role reuse, duplicate nonce, refused v45 signatures, mock injection gating, corrupt source pins, unavailable worker and independent-finality HOLD.

## Evidence and trust limits

- BRACE v45 signature verification is prerequisite to production admissions.
- Independent signer administration: UNVERIFIED.
- Physical or separately administered off-host registry: UNVERIFIED.
- Physical cold restart/power interruption: UNVERIFIED.
- Independent source operator enrollment: NOT ESTABLISHED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Historical BRACE v1–v46 regression and GitHub report readback: CI required.
- Original `A:/brace-i-id.html`: UNCHANGED.

The next genuine boundary is a separately retained, independently administered registry highwater with cross-host recovery witnessed through a physical cold-start ceremony. Do not conflate synthetic CI success with this evidence.
