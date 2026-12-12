# BRACE v44 — Two-Origin Retained Highwater Readback

BRACE v44 extends v43's strict read-only local SQLite audit with **two separately caller-pinned HTTPS retention claims**. Each origin is fetched twice without redirects, cross-checked against the exact independently supplied SHA-256 original, and required to claim the same trusted SQLite highwater, epoch, receipt count and predecessor tip. Origins must have distinct source hostnames and issuer identifiers. The local retained ledger is then reopened via v43's read-only Python worker and compared against the same caller pins. Missing external originals, SHA mismatches, changed bytes, competing tips, stale epochs, shared claimed source identity and missing SQLite files fail closed.

The original JSON claim is defined by `retainedTipClaimV44`; each original contains `domain`, `issuer`, `tip`, `epoch`, `recordCount`, and `previousTip`. Inputs to `verifyTwoOriginRetainedTipV44` are `databasePath`, `trustedStoredTip`, `expectedEpoch`, `expectedRecordCount`, `expectedPreviousTip`, and `pinnedOriginals`, with `source-a` and `source-b` each specifying `issuer`, `host`, `url`, and `sha`. There is no automatic discovery or issuance of custody keys.

This v44 step verifies externally served *claims* against independently supplied pins; the remote highwater claims are **not Ed25519 signed** and do not prove the identities or administration of their operators. They cannot substitute for the genuine signed custody chain or externally witnessed physical power loss. CI uses injected synthetic HTTP originals solely to assert refusal behavior and local readback agreement. No real off-host custody is onboarded or claimed.

- Cross-host readback code and 13 adversarial regression tests: committed.
- Local SQLite read-only check: inherited from v43; CI qualification pending.
- Original source signing and real independent administration: UNVERIFIED.
- Physical restart/recovery and independent off-host highwater: UNVERIFIED.
- External finality: HOLD.
- Local `A:/brace-i-id.html`: UNCHANGED.
- On error: `{{ why? [[ d i d (( u stop )) ]] }}`.

Next real qualification requires a separate independently operated administrator to supply and sign source originals, and an off-host cold-start ceremony that the auditor can actually observe.
