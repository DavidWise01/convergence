# SELF-BOUND-078 — Quantum Measurement Boundary

SELF 079 · Two-qubit mathematical measurement model.

The joint pure state belongs to H=C²⊗C². Measurement in the computational basis samples Born probabilities and applies the corresponding normalized projector. Measuring one subsystem of the Bell state (|00⟩+|11⟩)/√2 produces perfectly correlated sequential results in that basis. A product state has concurrence 0, the Bell state has concurrence 1; a local phase gate preserves concurrence and cannot signal via the other subsystem's marginal probability.

## Lifecycle
PREPARE → EVOLVE/TRAVERSE → MEASURE → APPEND SHA-256 RECEIPT → VERIFY.

The conceptual traversal remains MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT; returning to origin does not erase a receipt or advance custody. Recorded measurements are pseudo-random draws using a deterministic seed or explicitly supplied draws. A receipt stores the draw, outcome and postmeasurement state. The in-memory hash chain has no signatures and does not constitute persistent independently held custody.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_078.py -v`

28 cases cover normalization, projective collapse, Bell correlation frequencies, deterministic repeatability, no-signalling marginals, local phase preservation, J-hook retention, chain tampering and separately supplied pins.

## Limits
This is a classical computer simulation of the mathematical quantum measurement postulates. No hardware entanglement, physical wormhole, curved-spacetime quantum dynamics, independent custody, power-loss durability, or external finality are demonstrated.