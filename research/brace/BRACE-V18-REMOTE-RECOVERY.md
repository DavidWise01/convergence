# BRACE v18 — Remote Signed Recovery Original and CAS Audit

BRACE v18 adds a **commit-SHA-pinned HTTPS original-readback gate** around the v17 Ed25519 recovery statement and the actual v15 SQLite database. Its inputs are caller-enrolled and out-of-band: expected custodian name, independently supplied public key fingerprint, original SHA-256, pinned v13 source highwater, challenge nonce, URL and fetch adapter. Production verifier does not sign statements or create trust roots.

The verifier rejects mutable branch names and non-GitHub publication origins using v5's strict commit-SHA URL gate. It reads the remote bytes twice, enforces a bounded exact UTF-8 original, checks its SHA-256, validates the canonical v17 statement and Ed25519 signature, and reads SQLite with a new Python process to validate its exact version, retained tip and SHA-256 of the full canonical snapshot.

An optional append-only v18 audit receipt is written to **a different SQLite database** with version-checked compare-and-swap, acknowledging only after exact transaction readback. A caller-pinned audit tip is required to reopen retained observations. Every reopen re-fetches and re-verifies the remote signed original, original digest and actual source SQLite snapshot. Duplicate admission, competing CAS, substituted signing keys, stale challenges, wrong sources, forked remote bytes and retained journal alterations trigger fail-closed HOLD.

## Qualification scope

The adversarial tests deliberately model the HTTPS transport with a local fetch adapter and locally generated Ed25519 signing key, while using real SQLite subprocess readback for source and audit files. A separate CI job fetches the public report itself over live commit-addressed GitHub HTTPS twice, verifying **report availability only**. That does not qualify a real remote custodian response.

- Real remote custodian signing service: NOT CONNECTED.
- Independent administrator/key control: UNVERIFIED.
- Freshness of caller-supplied challenge by an outside party: UNVERIFIED.
- Power-loss / cross-host durability: UNVERIFIED.
- Signed original and transactional audit regression tests: subject to CI.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

## Next bound — BRACE v19

Introduce a genuinely separate challenge issuer/custodian enrollment record and authenticated remote highwater succession across host/domain boundaries. Require real independently maintained originals before considering any promotion of custody state.
