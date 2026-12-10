# CONVERGENCE-025 — Exact reconstruction from shadows

**Scope:** an exact theorem-fixture comparison of RQT-393, HJC-041, HJC-125, and Plato's Keystone. Not a new proof about absolute shtukas, nor an original Root XIX solution.

## Linear theorem

For linear maps P_i:V -> W_i, their combined observation map Phi(x)=(P_1(x),...,P_k(x)) is injective iff the intersection of all kernels is {0}. This follows exactly from ker(Phi)=intersection ker(P_i). For common input dimension n, injectivity is equivalent to rank of the stacked observation matrices being n.

HJC-125 reports rank-29 projections on dimension 32, meaning each individual map loses three dimensions. Their joint intersection of kernels is **not established by the per-projector ranks**. The accompanying test matrices are only synthetic rational coordinate projections, not the HJC-125 originals.

## CRT theorem

For coprime moduli 64,27,25, CRT is a bijection between residue classes modulo 43200 and the product of the three finite residue rings. The integer observation map is not injective: its kernel is 43200 Z. For example, 721 and 43921=721+43200 have identical observations. For an independently known interval of fewer than 43200 consecutive integers, at most one lift is possible.

RQT-393 uses a necessary quadratic-form congruence sieve; its reported 1/9000 admissible density does not establish a global norm -2 integer lattice vector.

## Fibonacci theorem

HJC-041 starts from T(a,b)=(b,a+b) with determinant -1 and exact integer inverse T^-1(c,d)=(d-c,c). The subsequent normalization v -> v/||v|| loses positive scale, e.g. (1,1) and (2,2) have the same normalized direction. A normalized shadow alone cannot recover integer ancestry.

## Plato's epistemic constraint

Source, appearance, interpretation and conclusion are distinct. Reconstruction claims require provenance and explicit assumptions; similarity of observations does not establish source equivalence.

## Qualification

Run: PYTHONPATH=research/shadows025 python -m unittest discover -s research/shadows025 -p 'test_*.py' -v

Eight exact unit tests cover single and joint synthetic projections, rational rank, CRT congruence recovery, ambiguity, bounded uniqueness and invalid moduli.

**HOLD:** this test suite does not replay original HJC-125 matrices, original RQT-393 Q or the Root XIX integer constraints. It tests general theorem fixtures.

Sources:
- https://github.com/DavidWise01/quanta/blob/main/research/RQT-393-THE-DEEPER-CRT-LIFT.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-041-UNITARY-SHADOW.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-125-COMMON-PROJECTION-GEOMETRY.md
- https://github.com/DavidWise01/I13-H1.1/blob/main/docs/KEYSTONE-PLATO.md

**Next:** acquire the actual HJC-125 projection matrices and independently certify common-kernel rank, then connect to RQT-393's local-global obstruction.
