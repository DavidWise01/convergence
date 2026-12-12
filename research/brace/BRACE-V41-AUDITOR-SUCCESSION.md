# BRACE v41 — Auditor-Signed Checkpoint Succession

BRACE v41 checks a new claimed auditor-checkpoint successor against a **caller-retained exact predecessor SHA**, expected epoch, retained original highwater, and the previously pinned auditor signature source. It first requalifies the v40 dual-origin auditor root and its historical signed witness-original bundle. The same auditor Ed25519 key must sign two canonical successor originals, one from each v40 root-source hostname, with separate challenges. Each original is fetched twice under strict HTTPS policies and compared against a separately caller-supplied URL/SHA-256 pin.

The two successor records must identify the same auditor, the source manifest's exact retained tip and audit SHA, and a caller-pinned immediate predecessor. Mismatched epochs, stale predecessor, substituted auditor key, changed original bytes, invalid signature, repeated challenge, unavailable source or competing upstream originals stop at `{{ why? [[ d i d (( u stop )) ]] }}`. The function is read-only: it does not invent, append, or automatically admit highwater.

**Evidence limits:** The predecessor and epoch are supplied and pinned by the caller, not discovered as an independent retained audit journal; this verifier does not prove that the predecessor is physically durable, that an issuer is independently controlled, or that the successor survives power loss. The two signing records in CI are synthetic, signed by the same locally generated test auditor key, with injected transport. Two signed claims of retention do not prove off-host retention.

- Protocol code and 12 new adversarial tests: committed, CI pending.
- Genuine separately controlled auditor and witness endpoints: NOT ENROLLED.
- Durable off-host highwater and independent physical cold-start evidence: UNVERIFIED.
- External finality: HOLD.
- Local `A:/brace-i-id.html`: UNCHANGED.
- Autonomous self-modification: DISABLED.

The next real qualification boundary needs an external administrator to retain and publish checkpoints across physical restarts with a separately witnessed trusted highwater. Do not promote a synthetic successor to external finality.
