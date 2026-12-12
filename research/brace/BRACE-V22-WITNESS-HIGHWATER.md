# BRACE v22 — Dual-Witness Signed Highwater and Revocation Readback

BRACE v22 introduces a signed checkpoint comparison layer above the original BRACE v21 authority-root rotation and revocation ledger. The verifier requalifies the complete v21 source chain on every reopen, including v20 enrollment, v19 dual-authority signatures, every original v21 root change, and countersigned rotations. It records the exact canonical SHA-256 of the retained v21 SQLite snapshot and the SHA-256 of the derived active-root fingerprints and revocation flags.

Two separately caller-enrolled witness public keys sign domain-separated originals containing the same pinned v21 highwater, snapshot digest, root-state digest, checkpoint epoch, exact previous v22 receipt and a witness-specific one-use challenge. Both originals are fetched twice from commit-SHA-addressed immutable publication URLs and verified against caller-supplied original SHA-256 pins. Conflicting highwater, incomplete originals, wrong signatures, replays, altered v21 source history, stale predecessor checkpoints or revoked-history substitution enter HOLD. A separate SQLite WAL/transactional CAS journal appends the paired original hashes and requires exact readback before acknowledging admission.

The v22 source is unchanged. Full-source readback occurs again after restart, using a caller-supplied v22 highwater. The test suite checks rollback, live original mutation, CAS competition, colliding challenges and conflicting signed root-state digests.

## Observed versus unresolved trust

The qualification fixture synthesizes **both witness keys and signed originals in one process** and uses modeled publication reads, while exercising actual SQLite subprocess transactions. This verifies the protocol's refusal rules but cannot establish independently controlled witnesses, independently administered keys, different hosts, independent retention, electrical power-loss durability, or external finality. The separately run HTTPS report check confirms public documentation bytes, not the witness originals. No real independent service has been connected.

- v22 protocol qualification: subject to CI results.
- Real independent witness administration: UNVERIFIED.
- Independent retained highwater: HOLD.
- External finality: HOLD.
- Autonomous recursive self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

On any error: `{{ why? [[ d i d (( u stop )) ]] }}` and no automatic repair.

## Next natural bound — BRACE v23

Qualify independently hosted signed witness originals against actual separate-domain readback. Prove administrative separation, independent challenge generation, retained highwater and cross-session recovery before considering any change in custody finality.
