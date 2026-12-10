# CONVERGENCE-026 — Original projection reconstruction gate

**Evidence finding:** The source tree of DavidWise01/toph-cortex at commit 2faa2742519267ddd2991c028579c792f3807b8f contains HJC-125 and HJC-132 reports, but no original six-matrix HJC-125 output file or HJC-132 separately delivered ZIP archive. HJC-132 expressly states that the archive was delivered separately and *not committed*. Accordingly, an HJC-specific common-kernel rank is **HOLD**; a recorded digest without actual bytes cannot be used as a matrix.

## Formal condition

Let the six rank-29 projectors act on Q^32 (if their entries are exact rationals). The joint map x -> (P_1 x, ..., P_6 x) is injective iff the vertically stacked 192x32 matrix has rank 32, equivalently the intersection of the six kernels is {0}. Six separate rank-29 statements imply only that each single kernel has dimension 3. Joint kernel dimension may be any value between 0 and 3, depending on the actual matrices.

HJC-125's reported mean retention and numerical eigensolver output do not prove exact joint injectivity. HJC-130 and HJC-131 describe exact *different* rational projection witnesses, but repository reports are not a substitute for their source certificates either.

## Executable gate

Run: \`python research/shadows026/verifier026.py ORIGINAL_BUNDLE.json TRUSTED_SHA256\`.

The bundle must contain six 32x32 exact rational matrices represented by strings, source identifiers, and a separately known trusted SHA-256 digest of the entire JSON. Verify each projector is exactly symmetric, idempotent and rank-29 before computing exact stacked rank. An input bundle supplied by the same untrusted source as its SHA pin is **not authenticated** merely because the bytes hash consistently; trusted provenance must be separately verified.

Do not infer missing matrices; return HOLD. Synthetic tests use 4x4 exact rational fixtures to verify both injective and non-injective joint observation and fail-closed behavior. Tests do *not* qualify original HJC-125 data.

## Evidence sources

- https://github.com/DavidWise01/toph-cortex/blob/2faa2742519267ddd2991c028579c792f3807b8f/memory/corpus-spine/research/hjc-rs/HJC-125-COMMON-PROJECTION-GEOMETRY.md
- https://github.com/DavidWise01/toph-cortex/blob/2faa2742519267ddd2991c028579c792f3807b8f/memory/corpus-spine/research/hjc-rs/HJC-132-PORTABLE-CERTIFICATE-FREEZE.md
- https://github.com/DavidWise01/toph-cortex/blob/2faa2742519267ddd2991c028579c792f3807b8f/memory/corpus-spine/research/hjc-rs/HJC-133-INDEPENDENT-EXACT-ARITHMETIC.md

**Next bound:** recover original bytes of the six HJC-125 matrices or HJC-132 ZIP, pin digest against independent artifact custody, then compute exact rank. Until then, **HJC-125 JOINT RECONSTRUCTION: HOLD**.
