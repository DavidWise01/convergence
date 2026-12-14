# SELF-BOUND-063 — Jacobi Frame Reconciliation

Series: SELF 064 · 2026-12-14

## Claim under qualification
Coordinate changes may preserve the same underlying observed state while signed histories must independently validate. A rotated coordinate representation is not a grant of historical authority.

## Deterministic fixture
- Signed Ed25519 observations from two locally generated signing identities.
- Pinned public keys and independently supplied expected historical anchor.
- SHA-256 hash of original synthetic bytes supplied to verifier.
- A proper two-dimensional orthogonal rotation R: R^T R=I and det(R)=+1.
- Canonical reconstruction R^T y of each signed coordinate observation.
- Jacobi eigendecomposition of the symmetric example A=[[5,2],[2,1]].
- Twenty tests covering mathematical correctness and adversarial signature/history/geometry cases.

## Decisions
- MATCH_SIGNED_HISTORY_AND_FRAME only when all enrolled signatures, source hashes, exact anchor and reconstructed coordinates agree.
- HOLD_CONFLICT when signed histories disagree, retaining both claims.
- HOLD_ANCHOR when consistent signed history disagrees with externally supplied anchor.
- HOLD_FRAME_DISAGREEMENT when signed history matches yet reconstructed coordinates disagree.
- HOLD_MISSING_WITNESS when fewer than two inputs are supplied.

## Scope and limitations
Read-only synthetic local test, no remote original-source retrieval. Both keys are controlled in the same fixture. A pair of valid keys is not proof of organizational independence. No independent custody, crash persistence or external finality is claimed. Geometric closeness never overrides signatures or historical conflicts.

Next: SELF 065 — Mandelbrot Recursive Anchor.

EXTERNAL FINALITY: HOLD
