# SELF-BOUND-007 — The Inverse Self: Original Address Recovery

Series: SELF 008 — The Inverse Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification pending.

## Definition

An identity is independent of the coordinates used to describe its location. An address must record identity ID, source chart, chart patch, frame ancestry, exact frame version IDs, and immutable history commitment.

## Forward frame chain

For rigid transforms `T_i(p)=A_i p+b_i` with `A_i^T A_i=I` and `det(A_i)=+1`:

```text
p_world = T_parent(T_child(T_local(p_original)))
```

Each transform stores its stable ID and immutable version digest. Do not replace version digests with references to mutable latest values.

## Reverse chain

```text
p_original = T_local^{-1}(T_child^{-1}(T_parent^{-1}(p_world)))
T_i^{-1}(w)=A_i^T(w-b_i)
```

Reversing in forward order is incorrect in general because rigid transforms do not commute.

## Reversible coordinate charts

Convert toroidal or spherical coordinates to Cartesian *before* applying the frame chain, then convert from Cartesian only after inversion with the original chart and patch/domain constraints. Preserve periodic angle equivalence modulo 2*pi; do not compare seam-crossing angles using raw subtraction.

Use `R>a>0`, `0<rho<a`, and finite coordinates for toroidal charts. Reject singular/underdetermined points. Canonicalize signed zero for serialized numeric coordinates, not for history events.

## Rejection and safety

- Reject unknown frame IDs, stale frame versions, wrong ancestry, non-rigid matrices, ambiguous chart patches, non-finite coordinates, and out-of-domain inverse addresses.
- Verification is deterministic for fixed input bytes and declared tolerances.
- On rejection, identity and committed history remain untouched. Any rejection event is separately appended only by an authorized append-only event process.
- Numeric round-trip success is not proof of signature validity, independent custody, or external finality.
- Do not assert globally invertible sphere↔torus *surfaces*; the common Cartesian workspace is the bridge only where both charts apply.

## Proposed qualification matrix

| Case | Expected |
| --- | --- |
| Identity + no-op frames | Same coordinate and ID |
| Noncommuting rotations and translations | Reverse-order recovery |
| Inverted parent-child order | Reject/mismatch |
| Parent version mismatch | Reject |
| Unknown chart patch | Reject |
| Torus core rho=0 | Reject |
| Angular seam crossing | Equivalent angle under modular normalization |
| Signed -0 | Canonical serialization +0 |
| Unchanged ledger digest | Require equal commitment |
| Artificially modified history | Reject |

## Trust boundary

```text
LOCAL -> CHILD -> PARENT -> WORLD
WORLD -> PARENT^-1 -> CHILD^-1 -> LOCAL^-1 -> ORIGINAL
IDENTITY: unchanged
HISTORY: retained, append-only
SPECIFICATION: COMMITTED if source readback succeeds
EXECUTABLE QUALIFICATION: HOLD
HOSTED DEPLOYMENT: HOLD until exact commit verified
EXTERNAL FINALITY: HOLD
```

Next: SELF-BOUND-008, the reflected self — preserve distinctions between self, non-self, and the observer's reflection under a separately verified involution.
