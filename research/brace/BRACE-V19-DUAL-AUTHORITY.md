# BRACE v19 — Dual-Authority Challenge Issue and Custody Response

BRACE v19 adds distinct **signed challenge issuer** and **signed custody responder** roles over the v1–v18 history. Production verifier enrolls exact caller-pinned Ed25519 keys and immutable GitHub commit-addressed publication originals. It does not create signing keys, challenge values, or trusted source highwater.

Each issuer original signs: v18 source tip, epoch ordinal, predecessor v19 receipt hash, one-use challenge nonce, and named custodian. Each responder original separately signs the same fields plus the issuer's exact original SHA-256 and its claimed retained source highwater. Both originals are fetched twice and compared against out-of-band SHA-256 pins. The signatures and public-key fingerprints are requalified on each restart.

An append-only v19 receipt binds the original URL/SHA pairs. SQLite WAL/transactional CAS requires the audit highwater and source requalification on reopen. Epochs must link their exact immediate predecessor and may not reuse challenge nonces or double-admit an original. Competing writers cannot both obtain an acknowledgment for the same SQLite version.

## Qualification scope and independence boundary

The adversarial Node fixtures generate both signing keys in one process and model the HTTP original transport while using a real SQLite CAS adapter. **This is protocol qualification, not actual independently governed custody.** Separate keys, endpoints, or custodian labels do not imply separate administrative control. v18 source requalification is a caller-supplied function whose authenticity depends on its production implementation. The live GitHub report readback merely demonstrates report publication; it is not original external custody evidence.

- Source v18 highwater: caller-pinned, not self-selected.
- Signing keys: locally modeled for regression tests; separate production administrators NOT ENROLLED.
- Independent cross-host custody: UNVERIFIED.
- Actual fresh external challenge issuer: NOT CONNECTED.
- Physical power-loss durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Mismatch stops at `{{ why? [[ d i d (( u stop )) ]] }}`, without automatic retry, re-enrollment, or alternate-branch promotion.

## Next bound — BRACE v20

Provision real, separately authenticated issuer and custodian services; collect live signed original readbacks from separate administrative domains; and independently retain a trusted checkpoint highwater before considering any change to external finality.
