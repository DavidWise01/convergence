# BRACE v6 — Signed Witness Enrollment and Succession

BRACE v6 is an additive witness-sidecar for BRACE v5. The caller supplies a pinned v5 highwater plus a callback that must requalify the full original source chain. The verifier never generates, rotates, or replaces enrollment keys.

## Enrolled witness model
Exactly two named witness slots, witness-a and witness-b, require separately caller-pinned Ed25519 public-key fingerprints and distinct public keys. Each signs a canonical enrollment challenge containing witness role, nonce, and the exact source v5 highwater. Neither two keys nor two signatures alone proves different administrative custody.

Each witness then signs canonical checkpoints with ordinal, source highwater, one-use nonce, and that witness's predecessor receipt hash. The global append-only journal retains exact signed checkpoint statements; reopen verifies every enrolled challenge, all retained Ed25519 signatures, the SHA-256 receipt chain, each witness ordinal and previous digest, and the caller's global highwater. Any altered original, unknown issuer, replay, rollback, conflicting checkpoint, or source mismatch is HOLD.

The included adapter and test witnesses are locally administered synthetic fixtures. No independent enrollment or live externally governed signing challenge has been provided.

## Explicit limitations
- Caller-supplied sourceVerify callback must verify real v5 publication/readback before meaningful v6 admission. A permissive callback is NOT evidence of source provenance.
- Memory-only synthetic stores are not production crash-safe, independently retained, or physically durable.
- The v6 witness checkpoint includes the pinned v5 source tip, but not a claim about factual truth or authority to deploy.
- No UI integration has been applied to the screenshot's local A:/brace-i-id.html file.
- independent_administration = UNVERIFIED
- independent_custody = HOLD
- external_finality = HOLD
- autonomous_modification = DISABLED

## Next natural bound — BRACE v7
Enroll real witness administrators with original, independently published signed challenge responses; require external retained highwater and process-restart readback from separate custody services. Qualify independent control as an explicit evidence requirement rather than inferring it from cryptography.
