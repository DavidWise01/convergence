# SELF-BOUND-080 — Quantum State Tomography Boundary

SELF 081 · December 15, 2026

## Model
A **classical numerical simulation** reconstructs a two-qubit density matrix using Born-rule measurement probabilities in all 9 settings (X,Y,Z) × (X,Y,Z). Pauli expectation values yield ρ = (1/4) Σ_{μν}⟨σμ⊗σν⟩ σμ⊗σν, including identity and marginal terms. Exact probabilities reconstruct Bell, singlet and product states. Finite simulated measurements introduce sampling error and can yield a linear-inversion matrix with negative eigenvalues; the implementation **retains the raw minimum eigenvalue** and separately projects onto the positive semidefinite, unit-trace set. This eigenvalue clipping is an illustrative estimate, not maximum-likelihood tomography.

## Tests
`python -W error::ResourceWarning -m unittest research/brace/self_bound_080.py -v`

32 tests cover trace, Hermiticity, pure-state identity, nine-setting Born probabilities, exact density reconstruction, finite-shot fidelity, positivity after projection, reproducibility, J-hook cycles, tamper detection and retained historical pins.

## Boundary
The ER tunnel is a conceptual state-transition edge, not physical general relativity. The historical SHA-256 ledger is in-memory and unsigned: no external independent custody, physical cold recovery or external finality. The simulator does not perform a laboratory quantum experiment or independently certify entanglement in hardware.