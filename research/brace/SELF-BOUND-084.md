# SELF-BOUND-084 — Shor Nine-Qubit Error Correction

SELF 085 · December 15, 2026

## State encoding

The nine-qubit Shor code encodes one logical qubit as
|0_L⟩=[(|000⟩+|111⟩)/√2]⊗3 and
|1_L⟩=[(|000⟩−|111⟩)/√2]⊗3.

An arbitrary normalized logical qubit α|0⟩+β|1⟩ becomes α|0_L⟩+β|1_L⟩ in the Hilbert space C^(2^9)=C^512.

## Stabilizers and error recovery

Eight commuting stabilizer generators are Z0Z1, Z1Z2, Z3Z4, Z4Z5, Z6Z7, Z7Z8, X0X1X2X3X4X5, X3X4X5X6X7X8. Their 8-bit ±1 syndrome distinguishes nine individual X errors, nine individual Y errors and three equivalent Z error classes, along with no error: 22 recoverable classes in total. Z errors on different physical qubits within the same triple are degenerate and share a correctable syndrome.

All 27 single-qubit Pauli fault injections are tested against arbitrary complex-amplitude logical superpositions and both logical basis states. The decoder corrects one of X, Y, Z anywhere in the nine physical qubits; combinations of two errors are **not** guaranteed recoverable. Superposed possible syndrome outcomes are refused rather than silently simulated as a deterministic measurement. In a full measurement simulator, probabilistic syndrome sampling and conditional projection would be required.

## Temporal ledger

Every encoding, fault, syndrome recovery and J-hook traversal is recorded in an in-memory SHA-256-linked receipt sequence. Returning to (0,0,0) preserves the history, and corrections do not modify authorized custody highwater.

The Mandelbrot → Julia → ER_TUNNEL → J_HOOK → ORIGIN_0 → Mandelbrot cycle is conceptual geometry, not a physical Einstein–Rosen bridge.

## Reproduce

`python -W error::ResourceWarning -m unittest research/brace/self_bound_084.py -v`

36 deterministic tests cover normalization, commutation-equivalent errors, unique and degenerate syndromes, one-error recovery, double-error limitations, state fidelity and temporal integrity.

## Trust and physics boundary

Classical 512-amplitude statevector simulation only. No quantum hardware, physical recovery, independent off-host custody, or external finality.