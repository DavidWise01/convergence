# SELF-BOUND-006 — Toroidal Coordinates and Reversible Chart Transitions

Status: SPECIFICATION / IMPLEMENTATION NOT YET QUALIFIED
Series: SELF 007 — The Toroidal Self
Date: 2026-12-13

## Identity invariant

An address is a representation, not an identity. Preserve `identity_id` and the append-only event ledger when changing coordinate charts. Never treat a round-trip numeric tolerance as historical receipt qualification.

## Embedded solid torus chart

Choose constants `R > a > 0`, and a point with `0 < rho < a`. Coordinates `(rho, theta, phi)` define

```text
x = (R + rho cos(theta)) cos(phi)
y = (R + rho cos(theta)) sin(phi)
z = rho sin(theta)
```

`theta` (poloidal) and `phi` (toroidal) are angles modulo `2*pi`. `R` and `a` are configuration parameters, not free position coordinates.

For Cartesian `(x,y,z)`, compute

```text
q     = hypot(x,y)
u     = q - R
rho   = hypot(u,z)
theta = atan2(z,u) mod 2*pi
phi   = atan2(y,x) mod 2*pi
```

Reject non-finite inputs; `rho <= 0` (the core circle makes `theta` undefined); `rho >= a`; `R <= a`; or `q == 0`. Validate the reconstructed point against the original with a declared tolerance and canonicalize floating-point signed zero for serialization.

## Local coordinate patches

No single continuous real-valued angular chart covers an entire circle without a seam. Use overlapping angle patches and represent angular values as equivalence classes modulo `2*pi`. Store a patch identifier and explicit transitions when crossing a branch cut. For angles `alpha`, `alpha+2*pi*k` are the same geometric address; serialized normalized values need a fixed convention.

## Spherical interoperation

Spherical and toroidal coordinates may describe the **same Cartesian point** on an overlapping admissible domain, but a sphere and a torus are not globally homeomorphic. Never claim a globally invertible sphere-to-torus mapping. Convert through Cartesian coordinates, checking both domain guards and seams. Spherical pole / origin degeneracies require alternate patches or rejection.

## Frame composition and reversal

Represent an oriented rigid frame by `T(p)=A p + b` with orthogonal `A` and `det(A)=+1`. Then `T^{-1}(w)=A^T(w-b)`. Compose local -> child -> parent -> world, record frame IDs and version digests, and reverse in opposite order. Reject stale or missing frame versions.

## Required qualification

1. Test forward and inverse toroidal coordinates on interior sample points with declared absolute/relative tolerance.
2. Test angles straddling 0 / 2*pi and chart-patch transition consistency.
3. Reject rho=0, rho>=a, R<=a, non-finite values, and ambiguous spherical poles.
4. Verify nested rigid-frame round trips and stale-version rejection.
5. Verify identity ID unchanged and history ledger append-only, including on rejection.
6. Assert deterministic canonical signed-zero encoding.
7. Obtain CI success on the exact commit and independent source readback.
8. Check GitHub Pages deployment and hosted readback of that exact commit independently.

No test execution, CI success, GitHub Pages deployment or independent custody finality is asserted by this specification.

```text
LOCAL -> CHILD -> PARENT -> WORLD
WORLD -> INVERSE(PARENT) -> INVERSE(CHILD) -> INVERSE(LOCAL)
IDENTITY: unchanged
HISTORY: retained
EXTERNAL FINALITY: HOLD until independently verified
```
