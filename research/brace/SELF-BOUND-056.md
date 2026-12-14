# SELF-BOUND-056 — Josephson Phase Witness
Series: SELF 057 · 2026-12-14

## Scope
This bounded SQLite/Ed25519 prototype tests two witness signing domains, signer-epoch succession, signed transitions, one-use challenge consumption, durable retained tips and restart readback. An integer/number phase field is simulation metadata, not a measured physical Josephson signal. The Josephson equation I = I_c sin(Δφ) is a visual analogy, not evidence of experimental synchronization.

## Verification
Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_056.py -v`.
The local 19-test suite passed on December 14, 2026. The current GitHub CI run is the authoritative qualification for the committed exact revision when completed.

## Refusal boundaries
Reject forged signers, replayed authorization, invalid epoch/highwater, tampered receipts, and altered genesis; hold stale external anchors, absent candidates, and conflicting signed transitions. No automatic finality or silent history replacement.

## Non-claims
The witness keys and their governance originate in one synthetic test fixture. No independent custody, external signed highwater ownership, physical Josephson measurements, or power-loss durability is proven.
