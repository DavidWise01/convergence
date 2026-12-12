# BRACE v20 — Signed Authority Enrollment and Historical Requalification

BRACE v20 adds a **separately signed authorization-original layer** above BRACE v19's dual-role challenge issuer and custody responder. Its verifier accepts **out-of-band** enrolled root public keys and fingerprints, names of two claimed authorities, two immutable commit-SHA-addressed signed enrollment originals, and a caller-pinned v19 receipt tip. It cannot manufacture its own custody trust roots.

Each enrollment original declares a precise authority, role, role-bound scope, original Ed25519 key and fingerprint, pinned v19 source highwater, epoch 1 and null predecessor. It is signed by that role's corresponding **authority root key**. The verifier fetches every original twice and checks the original's SHA-256 pin, canonical structure, Ed25519 signature, role/scope, subject signing key and exact expected source. The verifier reopens and requalifies the entire v19 signed source chain on every restart. A separate SQLite CAS journal may retain an append-only receipt binding both signed enrollment original hashes and v19 tip. Its caller-provided highwater is mandatory for recovery.

## Evidence limitation

All regression keys—including both authority roots and both v19 role signers—are generated within one test process. Modeled HTTPS adapters supply original bytes. This qualifies the verifier and its refusal rules, **not independent control of those keys or services**. Two distinct root keys and authority names cannot prove that any genuinely independent administrator authorized or retains a checkpoint. No actual external authority has been enrolled. The separate live HTTPS CI readback demonstrates GitHub publication of this report, not signed external witness custody.

- Root-signed role authorization protocol: subject to CI.
- Real independently administered trust roots: NOT CONNECTED / UNVERIFIED.
- Independently retained witness highwater: UNVERIFIED.
- Physical power-loss, cross-host durability, and live production custody: UNVERIFIED.
- External finality: HOLD.
- Autonomous modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Any discrepancy stops with `{{ why? [[ d i d (( u stop )) ]] }}`; no silent re-enrollment, credential rotation, automatic repair, or finality promotion.

## Next natural bound — BRACE v21

Obtain actually separately administered issuer/custodian enrollment roots and signed originals from verifiable external sources. Add explicit root rotation and revocation chains and real independent highwater retention; require audit of conflicting authority claims across restart before considering finality.
