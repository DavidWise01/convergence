# SELF-BOUND-062 — Hilbert Coherence Projection (SELF 063)

Date: 2026-12-14
State: local cryptographic qualification; external finality HOLD.

## Invariant
For normalized complex vectors ψ and φ, the squared overlap is |⟨ψ,φ⟩|². Overlap near 1 describes nearly coincident rays; overlap 0 describes orthogonal states. Neither measures independent authority or provenance.

Signed witness statements bind the original SHA-256 source digest, a claimed historical identity, tip, highwater and epoch, the signer domain, and bounded complex coordinates. The verifier authenticates each statement using a separately supplied pinned Ed25519 public key.

- Different signed history claims yield HOLD_CONFLICT, even if vectors have unit overlap.
- Agreement with one another but mismatch with the separately supplied anchor yields HOLD_ANCHOR.
- Matched signed histories yield MATCH_SIGNED_HISTORY, even when witness vectors are orthogonal.
- Missing witnesses yield HOLD_MISSING.
- Invalid signatures, duplicate signers, tampered source bytes, nonfinite coordinates, zero vectors and inconsistent vector dimensions are rejected.

## Scope
20 local unit tests pass with warnings as errors. No real independent source control, operator enrollment, external witness custody, or physical measurement is established. The test key registry and original bytes are fixture data. No automatic history mutation or promotion occurs.

Next: SELF 064 — Jacobi Frame Reconciliation: coordinate transformations must preserve authenticated history without overclaiming equivalence.
