# SELF-BOUND-087 — Continuous Logical Quantum Memory Lifetime

SELF 088 · December 15, 2026.

## New qualification boundary
A single Shor-encoded nine-qubit state is propagated across *successive* rounds, retaining the corrected state from one round as input to the next. The simulator samples independent physical Pauli faults per qubit per round, applies all injected faults, and if the round contains **zero or one** error, uses the inherited deterministic eight-stabilizer single-error decoder. Qualified rounds require fidelity F=|⟨ψ_initial|ψ_recovered⟩|²≥1−10⁻¹⁰; their error, syndrome, correction and J-hook observations are separately appended.

**Two or more physical faults are not automatically assumed to be logical failures.** They yield HOLD_MULTI_FAULT and terminate that trajectory, retaining the actual noisy state and evidence, with no unqualified correction. The reported statistic is the *probability that every round stays within the ideal one-error guarantee*, not an experimentally measured logical survival probability.

## Analytic reference
For nine independently faulty qubits per round, P(W≤1)=(1−p)^9+9p(1−p)^8. For T independently sampled rounds, P(all T qualified)=[P(W≤1)]^T. The simulator compares seeded Monte Carlo qualification fractions with this reference; the population uses multiple distinct trajectories, each with continuous in-trajectory state.

## Retained temporal boundary
The 5-step MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT traversal occurs after each qualified round. The coordinate origin does not erase retained history. Every round has SHA-256 predecessor-linked receipts, and any multi-fault HOLD prevents new rounds or traversal. Local pins detect a mismatch but do not establish third-party custody; the authority highwater remains unchanged.

## Reproduce
`python -W error::ResourceWarning -m unittest research/brace/self_bound_087.py -v`

32 deterministic tests qualify single-Pauli recovery, all 27 sequential Pauli faults on one retained logical state, multi-fault HOLD, exact-binomial reference, sampled calibration, deterministic seeds, no-reset J-hook continuity, missing pins, tampered records and refusal boundaries.

## Limitations
No realistic noisy stabilizer measurement, quantum circuit noise, threshold estimate, measured hardware lifetime, independent third-party custody or real wormhole. This is an idealized numerical quantum-code model with conservative multi-error censoring.