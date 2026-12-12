# BRACE v32 — Signed Off-Host Highwater Comparison and Cold-Recovery Gate

BRACE v32 adds a separate two-anchor checkpoint-verification and admission ledger above the verified BRACE v31 administrator enrollment. Each anchor's domain-separated Ed25519 original attests to the exact v31 retained tip, SQLite CAS version, full canonical snapshot SHA-256, holder identity, immediate predecessor, epoch, unique one-use challenge, and the peer anchor's enrolled public-key fingerprint.

On each reopen, the verifier checks the complete v31 signed historical chain and reads the current v31 SQLite snapshot before comparing any v32 evidence. It fetches both original statements twice from caller-allowlisted HTTPS origins through distinct readback adapter functions. It verifies identical bytes, immutable SHA-256 pins, canonical JSON, Ed25519 signatures, exact source bindings and predecessor continuity. The v32 SQLite CAS audit journal requires byte-for-byte post-write readback and an independently supplied caller-pinned highwater for any restart.

## Scope of proof

The tests generate the two anchor signing keys and modeled HTTP readback bytes in the same process. Different hostnames, transport functions and keys do **not** prove independently administered operators or real off-host persistence. They validate the modeled protocol's rejection behavior, not real network transfers, actual host separation, physical power-loss survival, or production custody finality. GitHub's separate live HTTPS check verifies publication of this report only.

- Historical and signed checkpoint regression tests: subject to GitHub Actions qualification.
- Independent administration: UNVERIFIED.
- Genuine off-host retained highwater: UNVERIFIED.
- Physical interruption/cold restart: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Any mismatch stops at `{{ why? [[ d i d (( u stop )) ]] }}`, without implicit trust escalation or retry.

## Next natural bound — BRACE v33

Connect independently governed external witness services with out-of-band public-key enrollment, real HTTPS signed-original readbacks, and retained cross-host highwater. Test genuine cold-start recovery with separate operators before considering changes to finality.
