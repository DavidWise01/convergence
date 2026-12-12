# BRACE v35 — Signed Cold-Restart Evidence Intake

BRACE v35 adds a read-only evidence intake stage over BRACE v34 governance and its original signed history. It requires the complete v34 verifier to qualify before considering new assertions. Each supplied remote restart original must be double-read through strict HTTPS transport, match a caller-pinned SHA-256 digest and an out-of-band pinned Ed25519 key, and bind role, claimed administrator, operator, the exact v32 retained highwater, v32 original SHA, v34 signed governance original SHA, distinct before/after boot identifiers, a sequence, and unique challenge.

A missing external evidence package yields an explicit **HOLD result**, not an automatic substitute. Malformed, changed or conflicting supplied evidence produces a fail-closed `BraceHold`. The v35 verifier **does not append a durable receipt or assert any external finality**, since real operator and hardware recovery evidence is not yet available.

## Proof limitations

All new v35 regression originals and private signing keys are synthetic and live in one test process. A signer claiming to have rebooted is **not evidence that a physical host rebooted**. Different hostnames, cryptographic keys, boot labels, or signed governance claims do not establish independent administrators, off-host survival, physical interruption, or externally audited finality. The GitHub workflow's HTTPS job checks this report only.

- Historical v1–v35 protocol tests: subject to GitHub qualification.
- Actual independent custody services: UNVERIFIED.
- External persistent highwater and cold restart: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Mismatch: `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next actual qualification bound

Obtain real independently administered administrator and witness public keys, actual immutable published originals and a verified off-host persistence/restart audit. Without those external actors, additional synthetic test layers do not advance independent finality.
