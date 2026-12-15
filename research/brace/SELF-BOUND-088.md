# SELF-BOUND-088 — Noisy Syndrome Measurement and Temporal Voting

SELF 089 · December 15, 2026

## What changes
The continuous nine-qubit Shor logical-memory state from SELF-BOUND-087 now receives **classically noisy readings of eight stabilizer signs**. Each sign is independently inverted with probability q on each readout. An odd number r≥3 of repeated readings is collected and retained individually. A per-stabilizer majority sign is computed. Every bit's absolute voting margin must be at least a fixed odd threshold m≥1, by default m=3. Insufficient margins cause HOLD_AMBIGUOUS. Syndromes outside the known correction lookup cause HOLD_UNKNOWN_SYNDROME. There is no automatic correction when evidence is insufficient.

For an ideal repeated single sign with independently flipped readings, the theoretical probability that a plain majority sign is wrong is Σ_(k=(r+1)/2)^r C(r,k)q^k(1−q)^(r−k). This quantity is not the full decoder error probability when an additional confidence margin and syndrome decoding are applied.

## Bounded correction
At most one physical Pauli fault X/Y/Z is admitted per round. More than one causes HOLD_MULTI_FAULT before syndrome correction. Each accepted voted syndrome selects a Shor correction. The simulator uses access to the **true reference logical state** to evaluate the resulting fidelity. If it is below 1−10⁻¹⁰ the simulator stops with HOLD_FIDELITY; this is a qualification oracle, **not an observation available in real quantum hardware**. Only qualifying rounds traverse the entire Mandelbrot → Julia → ER_TUNNEL → J_HOOK → ORIGIN_0 → Mandelbrot conceptual cycle, preserving the corrected state without resetting.

## Retention
Every physical fault, each of r noisy syndrome readings, the aggregated vote, the correction (if qualified), HOLD (if refused), and J-hook edge is appended to a SHA-256 predecessor-linked **in-memory, unsigned** ledger. An explicitly supplied retained pin can detect divergence. The model cannot advance external historical custody or claim physical cold-start durability.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_088.py -v`

32 cases cover majority probabilities, wrong-sign and inadequate-margin refusal, all 27 single-Pauli error positions/types, two successive rounds, high-noise hold, tamper detection, pin mismatch, deterministic seeded readings and authority preservation.

## Limits
This is a classical simulation using *readout-bit-flip noise*, not circuit-level syndrome extraction with noisy ancillae, correlated faults, leakage, measurement backaction, hardware quantum error correction, or a physical Einstein–Rosen bridge. External independent custody and external finality remain HOLD.