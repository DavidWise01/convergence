# SELF-BOUND-004 — Unified Typed Transitions and Append-Only Identity

## Verified predecessor
SELF-BOUND-003 GitHub Actions run 49138050491 and final GitHub Pages deployment 49138058481 both completed SUCCESS. Their qualified software model uses symbolic coordinates, not calibrated physical positions.

## Unified transition operators

The engine `self_bounds_004.mjs` permits any valid sequence of ten one-unit operators:

| Domain | Operators | Policy |
|---|---|---|
| Planetary sphere | `SPHERE ±1` | No implicit wrap; −5 and +5 are hard endpoints |
| Calendar | `YEAR ±1`, `MONTH ±1`, `DAY ±1` | Gregorian rollover and leap-year validation; reject lossy date clipping |
| Clock | `HOUR ±1`, `MINUTE ±1`, `SECOND ±1` | 24-hour carry/borrow into Gregorian date |
| Angular | `DEGREE ±1`, `ARCMINUTE ±1`, `ARCSECOND ±1` | Exact 360-degree cyclic arithmetic |

All operators preserve the cosmic referents and immutable `entityId`. Each operation creates a new `SELF-BOUND-004-RECEIPT` with a strictly increasing ordinal, exact predecessor SHA-256, before/after coordinate keys, operator and delta, and `externalFinality:HOLD`.

The `verifySequence()` function begins from the original v002 genesis and recomputes every v004 successor. `compose()` accepts a bounded list of explicit typed operator/delta objects. Invalid step types, skipped ordinals, repeated receipts, tampered inherited fields and broken predecessor history are rejected.

## Order and reversibility

The same final coordinates may be reached by different sequences. Their receipt highwaters are intentionally different because historical order matters. Valid one-unit operations can be inverted to return to an earlier address without erasing the additional history.

The transition engine is **deterministic and ordered**, not generally order-independent. A composed set with an invalid intermediate date or sphere remains invalid even when another ordering would succeed.

## Critical semantics

- The `SELF-BOUND-001` calendar field ordering remains `year, day, month`; the canonical key preserves it.
- Leap seconds and time zones are not inferred.
- If a calendar month or year transition would make the day invalid (e.g., Jan 31 to Feb), the operation is refused rather than silently clipped.
- The normalized unsigned angular coordinate wraps at 360 degrees; a sphere never wraps beyond ±5.
- The symbolic 1,485-slot product is a structural label index, not an astronomical population, a count of chronological instants, or a biological/AI consciousness measure.
- No real physical evidence, self-awareness claim, off-host custody or external finality follows from these tests.

## Qualification

36 regression tests cover ten operator inverses, mixed compositions, order-dependent receipts, Gregorian leap/rollover rules, angle wraps, sphere endpoints, identity persistence and history replay/forgery rejection. CI executes Node 22 and 24 with an exact commit-pinned source/report HTTPS double-read. [GitHub Actions run 49138488241](https://github.com/DavidWise01/convergence/actions/runs/49138488241) completed SUCCESS on Node 22 and Node 24 (36/36 tests passing on both), and exact commit-pinned source/report HTTPS double-read completed SUCCESS.

**External finality: HOLD.**

**Hegemonic. Diodic. Temporal.**
