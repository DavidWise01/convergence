# SELF-BOUND-073 — Jacobi Phase Reconciliation

SELF 074. Two-dimensional normalized complex vectors are transported through real orthogonal (therefore unitary) rotations. The inverse witness frame restores a common canonical basis. The Hermitian overlap is invariant under common unitary rotations, but geometric equivalence does not grant historical signing authority.

## Decision priority
Validate original source digest, signing-domain key, signed frame angle and observed vector; verify the append-only SQLite hash chain and separately retained checkpoint pin. Missing distinct witnesses: HOLD_MISSING_WITNESS. Competing signed tips/highwater: HOLD_CONFLICT, before comparing frames. Matching signed histories but inconsistent canonical vectors: HOLD_FRAME_DISAGREEMENT. Otherwise MATCH_SIGNED_HISTORY_AND_FRAME.

## Strict tests
`python -W error::ResourceWarning -m unittest research/brace/self_bound_073.py -v`

25 synthetic qualifications: complex overlap, orthogonal observations, invalid input and angle, valid rotated agreement, conserved overlap, phase-equivalent conflict, modified signed angle, chain tamper, replay refusal and retained checkpoint truncation.

Local synthetic Ed25519 keys and SQLite fixtures do not establish independent custody, power-loss durability, or external finality.