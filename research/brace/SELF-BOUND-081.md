# SELF-BOUND-081 — Quantum Evolution and Decoherence

SELF 082 · December 15, 2026.

## Formal mathematical model
A classical numerical simulator represents a pair of qubits through a positive semidefinite unit-trace 4×4 density matrix ρ. A local unitary phase U = I⊗diag(1,e^{iθ}) evolves ρ to UρU† without changing purity or entanglement. An independent modeled dephasing channel on the second qubit applies the completely positive trace-preserving map E_p(ρ)=(1−p)ρ+p(I⊗Z)ρ(I⊗Z) for 0≤p≤1/2.

For the Bell state |Φ+⟩, the channel has purity (1−p)²+p²; negativity max(0,(1−2p)/2); concurrence max(0,1−2p); Z⊗Z correlation 1; X⊗X correlation 1−2p; and maximal CHSH magnitude 2√(1+(1−2p)²). At p=1/2 the entanglement vanishes and the state is a separable mixture. These claims apply to the modeled Bell phase-flip family; they are not a general formula for arbitrary states.

## Temporal boundary
MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT is a conceptual state-transition graph. Each state evolution appends an in-memory SHA-256-chained receipt including density-matrix amplitudes, purity and negativity. A return to coordinate zero leaves history intact. Evolution cannot change authorized historical highwater.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_081.py -v`

34 deterministic tests cover trace, Hermiticity, positive semidefiniteness, local unitary reversibility, dephasing and partial-transpose negativity, ideal vs noisy CHSH bound, receipt integrity and pinned temporal history.

## Scope limits
This is a classical simulation rather than experimental quantum hardware. The Einstein–Rosen-inspired tunnel is only a visualization metaphor. The ledger has no signatures or durable independent custody; external physical cold recovery and external finality HOLD.