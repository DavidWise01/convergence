# SELF-BOUND-075 — Julia Custody Succession

SELF 076. Two distinct Ed25519 synthetic roles separate signed successor **proposal** from authorized **admission**. A proposal alone cannot mutate the retained current anchor. An admission must name the exact signed proposal digest and the current trusted parent checkpoint. If two different successor checkpoints compete for that same parent, HOLD_COMPETING_SUCCESSORS blocks admission while preserving both proposals. Stale parent, unknown proposal, forged role, replay and rollback are refused.

Bounded Julia orbit observations are inert; repeated computation grants no signing authority.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_075.py -v`

20 unit tests cover synthetic signatures, proposal/admission separation, conflicting branches, wrong keys, stale admission, replay, rollback, source substitution and sequential promotion.

## Trust boundary
This is an in-memory synthetic state machine, not a durable append-only or crash-safe implementation. External third-party custody, physical cold recovery, and external finality remain HOLD.