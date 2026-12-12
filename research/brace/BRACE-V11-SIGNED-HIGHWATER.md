# BRACE v11 — Signed Fresh-Challenge Highwater and Custody Gate

BRACE v11 builds a **verification protocol** for claimed external custody, while preserving the BRACE v1–v10 chain. The caller provides an exact v10 source highwater, two pinned v9 view tips, a callable original-chain requalification gate, and two separately enrolled administrator Ed25519 public key fingerprints. It cannot manufacture or assume administrator independence.

Each signed original response binds: domain `BRACE/EXTERNAL-HIGHWATER/v11`, administrator, challenger-supplied nonce, v10 source tip, two v9 highwater tips, ordinal, exact predecessor receipt, and the administrator's retained checkpoint highwater. All original bytes are preserved in an append-only BRACE receipt, cryptographically verified on every reopen. Distinct administrators must report the same exact highwater; disagreement is HOLD, not an automatic choice of a convenient branch. One-use challenges are enforced across both administrator slots. Restart requires a separately caller-pinned journal highwater and a fully matching retained record collection. Every write requires exact readback.

## The missing independent-evidence boundary

A caller-issued nonce is only *fresh* if issued through a trustworthy external process. The software cannot establish freshness from a string length or a locally generated nonce. The synthetic tests generate both keys in one process and store signed responses in memory. **They do not provide an actual independent administrator, independent durable custody, or live challenge endpoint.** No production sourceVerify implementation has been connected to real external custody. Reusing the same storage administrator behind two signing keys invalidates any independent witness claim.

## Fail-closed rules

Changed signed original, incorrect key fingerprint, replayed challenge, stale predecessor, missing historic record, partial/changed readback, conflicting retained highwaters, altered source tips, and unavailable trust anchors trigger `{{ why? [[ d i d (( u stop )) ]] }}`.

- Synthetic verifier and regression qualification: subject to GitHub CI
- Authenticated independent administration: **UNVERIFIED**
- Independent durable retention: **HOLD**
- External finality: **HOLD**
- Autonomous recursive self-improvement: **DISABLED**
- Actual `A:/brace-i-id.html` interface: **UNCHANGED**

## Next natural bound — BRACE v12

Integrate real independently administered challenge endpoints and independently retained signed highwater originals. Add anti-replay protection backed by crash-safe external storage and explicit evidence of source-domain separation. Do not relax HOLD without independently verifiable trust-root custody.
