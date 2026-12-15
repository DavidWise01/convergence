# SELF-BOUND-079 — Bell–CHSH Correlation Boundary

SELF 080 · December 15, 2026

## Quantum-state mathematical model
This finite-dimensional **classical simulator** evaluates ideal joint spin measurements for the two-qubit singlet |Ψ⁻⟩=(|01⟩−|10⟩)/√2. At coplanar detector angles a and b, the model uses E(a,b)=−cos(a−b) and Born joint probabilities P(s,t|a,b)=(1+s t E)/4, where s,t are ±1. Each local marginal is 1/2 and cannot convey remote measurement settings (no signalling).

For a=0, a'=π/2, b=π/4, b'=−π/4, the CHSH expression S=E(a,b)+E(a,b')+E(a',b)−E(a',b') is −2√2. All 16 deterministic local assignments A0,A1,B0,B1∈{−1,+1} obey |S|=2. The simulation uses independent setting-specific pseudo-random shots and deterministic seeds to qualify numerical estimates near −2√2.

## Historical / geometric boundary
MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT. Every CHSH summary appends a chained observation receipt with deterministic setting counts; returning to coordinate zero does not erase prior receipts. There are no signed witnesses or external custody admissions in this increment. A separately retained tip may detect truncation in the in-memory chain, but it is not an off-host checkpoint.

## Verification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_079.py -v`

32 tests cover singlet normalization, mathematical anti-correlation, joint probability normalization and no-signalling marginals, ideal CHSH = 2√2 in magnitude, all deterministic local bounds, seeded sampling, statistical qualification, J-hook traversal and append-only hash-chain tampering.

## Limitations
A simulation assuming quantum Born probabilities is **not an experimental Bell test** and does not establish loophole-free physical nonlocality, spacetime wormholes, quantum gravity, persistent custody, or external finality.