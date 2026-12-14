# SELF-BOUND-061 — Josephson Coherence Boundary

SELF 062, December 14 2026.

## Purpose
Separate mathematical Josephson phase coherence from authenticated historical agreement. The ideal DC relation is `I = Ic sin(phi)`; here it is computed over synthetic numerical values, not measurements from a quantum device.

## Protocol
Each synthetic witness signs a canonical observation containing a pinned source digest, domain, historical identity/tip/highwater/epoch, phase, critical current and computed current. The read-only verifier checks each signature and phase-current consistency, requires distinct pinned domains and keys, and compares the signed historical statements independently of numeric phase alignment.

- Valid signatures, identical history and matching separately supplied anchor: `MATCH_SIGNED_HISTORY`.
- Different authenticated history claims: `HOLD_CONFLICT` retaining both claims.
- Agreement between signers but mismatch with anchor: `HOLD_ANCHOR`.
- Missing distinct witness count: `HOLD_MISSING`.
- Forgery, duplicate signing key, invalid phase or source mismatch: `Refusal`.

## Local verification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_061.py -v`: 20 local tests passed. GitHub Actions must qualify the exact revision separately.

## Limits
Ed25519 keys, genesis bytes and authority pins are synthetic fixtures. Multiple pinned keys do not establish independent operator ownership. No independent external custody, archival durability, quantum measurement, or external finality is claimed. The image is an illustrative Josephson-junction schematic, not laboratory apparatus.

Independent custody: HOLD. External finality: HOLD.
