# SELF-BOUND-068 — Jacobi Bifurcation Conservation

SELF 069: Signed witness frames are transformed back to a canonical coordinate system using the inverse of an orthogonal rotation. Matching reconstructed vectors never override conflicting signed historical tips or highwater.

## Decisions
MATCH_SIGNED_HISTORY_AND_FRAME; HOLD_CONFLICT; HOLD_FRAME_DISAGREEMENT; HOLD_MISSING_WITNESS; HOLD_PIN_MISMATCH. Invalid signatures and chain tampering raise ValueError.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_068.py -v`

Twenty synthetic tests exercise rotation, signed history, conflicting branches, restarts, truncation pins, and tampering. The signing keys are local synthetic fixtures. No independent custody or physical crash durability is established.