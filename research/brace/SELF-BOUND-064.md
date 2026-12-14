# SELF-BOUND-064 — Mandelbrot Recursive Anchor

Series: SELF 065 — The Mandelbrot Recursive Anchor
Date: 2026-12-14

## Qualification invariant
For the recurrence `z[n+1]=z[n]^2+c` with `z[0]=0`, a bounded deterministic escape-time calculation is computed separately from historical authority.

- Computational iterations and repeated computations do not count as independent witnesses.
- Original history bytes must match the digest referenced by each signed Ed25519 claim.
- Each distinct pinned signer may contribute at most one claim.
- Two matching claims must also match the separately supplied accepted historical anchor.
- Differing signed identity/tip/highwater/epoch -> `HOLD_CONFLICT`.
- Agreeing signatures with stale external anchor -> `HOLD_ANCHOR`.
- Fewer than two unique pinned signers -> `HOLD_MISSING_WITNESS`.
- Invalid signers, duplicate claims, altered original bytes, invalid computation -> refusal.

## Test result
`python -W error::ResourceWarning -m unittest research/brace/self_bound_064.py -v` — 20 tests passed in a local container on 2026-12-14.

## Boundary
These are fixture signing keys controlled by one test process. A pair of distinct public keys **does not** establish separate operators, third-party custody, original independent acquisition, production anti-rollback durability, or external finality. No accepted historical highwater is mutated by this read-only verification function.

## Interpretation
The genuine Mandelbrot escape-time recurrence illustrates recursion; it does not itself establish signing authority. Identity and history remain externally pinned. External finality: HOLD.

## Next
SELF 066 — Julia Bifurcation Ledger: numerical divergence under distinct signed histories with explicit fork evidence.
