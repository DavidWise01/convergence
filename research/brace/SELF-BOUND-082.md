# SELF-BOUND-082 — Quantum Recovery and Recoherence Boundary

SELF 083 · December 15, 2026

## State and environment
Two-qubit Bell state |Φ+> is represented as a normalized vector ψ ∈ C⁴; one environment qubit extends this to C⁸. A coherent *unitary dilation* with blocks U_p = [[√(1-p) I₄, −√p (I⊗Z)],[√p (I⊗Z), √(1-p) I₄]] maps ψ⊗|0> to √(1-p) ψ⊗|0> + √p (I⊗Z)ψ⊗|1>. Tracing out the environment produces the two-qubit phase-flip channel E_p(ρ)=(1-p)ρ+p(I⊗Z)ρ(I⊗Z).

At p=1/2 the reduced two-qubit Bell state becomes a mixed separable state of purity 1/2 and negativity zero. **No unitary acting only on that reduced state can restore purity**, because unitary conjugation preserves eigenvalues and purity. Conversely, when the environment is coherently accessible and the exact interaction is known, applying the inverse of the joint unitary restores the initial pure state. This reversal is an in-principle model, *not* recovery from an irreversibly lost real-world environment.

A local system phase is explicitly applied to both environment sectors of the joint wavefunction and tracked, allowing inverse local phase followed by inverse joint dilation. Recovery receipts distinguish "LOCAL_UNITARY" from "JOINT_RECOVERY" and preserve the original J-hook timeline.

## Temporal graph
MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT. Every operation appends an in-memory SHA-256-linked receipt containing the reduced density matrix, its purity, parameters, stage and logical sequence. Return to origin does not erase history or authorize new custody highwater. The ER edge is conceptual geometry, not a physical wormhole.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_082.py -v`

28 deterministic cases test dilation unitarity, partial trace against an explicit channel, local unitary nonrecovery, environment-enabled coherent recovery, state normalization, simulation sequence and historical refusal gates.

## Limitations
No physical quantum system, physical retrieval of a real environment, external custody, cold-restart storage, actual gravitational entanglement or external finality is claimed.