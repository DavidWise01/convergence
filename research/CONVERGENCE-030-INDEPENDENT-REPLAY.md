# CONVERGENCE-030 — Independent Frozen Certificate Replay

**Scope:** compare the original source bytes with a separately frozen certificate, recompute the exact rank independently, and check full-rank or non-injectivity witnesses without importing CONVERGENCE-029 in the *verifier*. The tests may use the 029 producer to make synthetic fixtures.

## Proof condition

For exact source rows of a stacked projection matrix M with n columns, independently compute rank(M) over Q. If rank=n, a selected n-row minor with nonzero determinant is an independently checked full-rank witness. If rank<n, a nonzero vector v with Mv=0 proves non-injectivity; **one such vector does not prove that the nullity is exactly n-rank**. To establish that exact nullity, CONVERGENCE-030 separately eliminates all original matrix rows over exact rationals, independently of the certificate producer.

The original HJC-125 rank-29 projectors are **NOT PRESENT** in the inspected public source data. HJC-130–133 concern later and different rational projectors; do not conflate them.

## Replay security boundary

Both input bundle and certificate must be accompanied by **separately trusted SHA-256 pins**. The verifier checks byte identity before JSON parsing; checks source provenance, projector symmetry, idempotence and individual rank; independently calculates stacked rank with rational forward elimination; verifies the producer's rank/nullity/injectivity claims; and checks a determinant using rational LU (not producer's Bareiss) or an exact nonzero nullvector.

A caller who forges both document and pin is not an independent custodian. Local synthetic tests demonstrate internal correctness and rejection, not historical provenance.

## Usage

```sh
python research/shadows030/replay030.py bundle.json TRUSTED_BUNDLE_SHA256 cert.json TRUSTED_CERT_SHA256
PYTHONPATH=research/shadows029:research/shadows030 python -m unittest discover -s research/shadows030 -p 'test_*.py' -v
```

Default original-source expectation: six 32x32 symmetric idempotent rank-29 rational projectors. The tests explicitly use two *synthetic* 4x4 rank-3 coordinate projectors so that both positive and negative cases are testable without original HJC data.

**Twelve controls:** valid complementary rank, valid shared kernel, missing bundle, bundle mutation, certificate mutation, forged determinant, duplicate row indices, forged nullvector, false nullity, altered source binding, false full-rank claim, and changed projector shape with updated hashes.

## Audit state

- Certificate mechanism: executable exact checks.
- Independent checker: does not import the 029 producer implementation.
- Historical HJC-125 six original matrices: **HOLD**.
- Original joint reconstruction claim: **HOLD**.
- Independent archive custody: **HOLD**.

Research ancestors:
- https://github.com/DavidWise01/convergence/blob/main/research/CONVERGENCE-029-EXACT-RANK-WITNESS.md
- https://github.com/DavidWise01/toph-cortex/blob/main/memory/corpus-spine/research/hjc-rs/HJC-125-COMMON-PROJECTION-GEOMETRY.md

**Next:** seek the frozen original bytes and verify historical SHA-256 source custody before interpreting any result as HJC-125.
