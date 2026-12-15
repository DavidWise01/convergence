# SELF-BOUND-074 — Mandelbrot Custody Horizon

SELF 075 · December 15, 2026.

## Governing invariant
The bounded Mandelbrot iteration z(n+1)=z(n)^2+c is observation only and cannot advance historical custody. An independently supplied, domain-separated Ed25519-signed checkpoint records (ledger count, chain tip, source SHA-256, highwater). The verifier reads but does not rewrite the anchor. The custodian identity is a synthetic third key in the tests, not an independent external custodian.

## Refusal order
Malformed signing authority, altered original bytes and tampered receipts reject. Competing signed witness tips/highwater yield HOLD_CONFLICT. A ledger grown or truncated after an anchor yields HOLD_PIN_MISMATCH. Authenticated highwater above the signed anchor yields HOLD_UNAUTHORIZED_PROMOTION. One witness remains HOLD_MISSING_WITNESS no matter how many computational iterations occur.

## Qualification
Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_074.py -v`.

25 synthetic tests cover the inherited math and custody refusal tests plus valid anchors, highwater conflicts, stale pins, forged anchors and iteration replay. This does not establish independent custody, fsync/power-loss durability, physical cold recovery or external finality.