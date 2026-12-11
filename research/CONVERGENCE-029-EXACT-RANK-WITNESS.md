# CONVERGENCE-029 — Independent Exact Joint-Rank Witness

## Historical evidence boundary

Inspected the TOPH Cortex HJC-125, 129, 130, 131, 132, and 133 research descriptions. HJC-125 reports six **rank-29 numerical** projection matrices on a 32-dimensional space, whereas HJC-130–133 certify two **lower-rank exact rational** projection witnesses. These are different artifacts and must never be silently substituted.

The original six HJC-125 matrices and frozen HJC-132 certificate archive have not been recovered from the inspected sources. Accordingly **HJC-125 original joint rank: HOLD**. No independently verified recovery of the historical artifact is claimed.

## New mathematical qualification

For exact rational original input matrices P1...P6, separately authenticated with a trusted bundle digest, verify every P_i is a 32x32 symmetric idempotent rank-29 matrix, then stack their 192 rows and compute joint rank by exact rational elimination.

The verifier emits a checkable certificate:

- If the stacked map has full column rank, the certificate consists of 32 independent **original source-row indices** and their **nonzero exact determinant**. A separate Bareiss integer-arithmetic determinant computation checks the claim.
- If the stacked map is deficient, it constructs a **nonzero exact rational kernel vector** and verifies all original rows annihilate it.

Both cases can be rechecked without trusting the rank search. Neither exact matrix correctness nor a self-consistent digest proves *historical originality*: external archival custody and the upstream source commitment must be verified independently.

## Running

Install Python 3.13 or later and run:

```sh
python research/shadows029/certificate029.py ORIGINAL_BUNDLE.json TRUSTED_SHA256
PYTHONPATH=research/shadows029 python -m unittest discover -s research/shadows029 -p 'test_*.py' -v
```

The input is the 026 JSON matrix format with exact rational strings. No historical HJC-125 matrix bytes are packaged in this implementation. Nine synthetic-only tests exercise missing source, digest substitution, full rank, shared kernel, forged determinant, forged null vector, fractional Bareiss calculation, nonsymmetric projector and incorrect rank.

## Original report citations

- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-125-COMMON-PROJECTION-GEOMETRY.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-130-EXACT-RATIONAL-PROJECTION-WITNESSES.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-132-PORTABLE-CERTIFICATE-FREEZE.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-133-INDEPENDENT-EXACT-ARITHMETIC.md

**Next: recover the historical six original matrices; do not infer rank from the existence of later rational certificates.**
