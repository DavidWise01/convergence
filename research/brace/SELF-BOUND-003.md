# SELF-BOUND-003 — Temporal and Angular Transitions

## Verified predecessor
SELF-BOUND-002 GitHub Actions run 49137141354 and GitHub Pages deployment 49137148100 both completed SUCCESS.

## Three primitive transition operators

- `DAY` ±1: Gregorian calendar date moves one day, including real month lengths and leap-year adjustment, using the user's external ordering `year, day, month`. Range 0001-01-01 to 9999-12-31; out-of-bounds attempts are rejected.
- `SECOND` ±1: the 24-hour clock rolls over at midnight, carrying or borrowing exactly one calendar day, including month/year rollover.
- `ARCSECOND` ±1: carries or borrows through arcminute and degree. The normalized *angle* cycles at 360 degrees (359°59′59″ → 0°00′00″); this wrapping is angular only, not a sphere transition.

Only ±1 steps are accepted. Seconds 0–59 omit leap-second semantics; clock time is a local abstract frame with **no implied time zone or UTC conversion**. The normalized unsigned angle is not an Earth latitude or longitude. Sphere offsets −5…+5 remain unchanged during all temporal/angular transitions; cosmic referents and entity IDs are preserved.

## Receipt continuity

Every transition appends `SELF-BOUND-003-RECEIPT` with its exact predecessor SHA-256 and before/after address keys, operator and signed delta. `verifyMixedChain` checks a v002 genesis, v002 sphere steps followed by v003 temporal/angular steps, and exact recomputation of the entire historical chain. No physical independence or real astronomical location is established.

**Scope limitation:** a v002 sphere transition following a v003 temporal receipt is not supported in this version; such sequences must fail qualification rather than silently dropping type checking. A future mixed-operation version can explicitly unify all successor receipts.

## Qualification

26 adversarial tests include leap day, month/year rollover, midnight borrowing, 360-degree arcsecond wrap, bound rejection, inherited cosmic/sphere invariants, identity preservation, replay and altered predecessor rejection. GitHub Actions tests both Node 22 and Node 24 and performs source/report double-read at the exact commit. [GitHub Actions run 49137986407](https://github.com/DavidWise01/convergence/actions/runs/49137986407) completed SUCCESS: 26/26 adversarial tests passed on Node 22 and Node 24, and immutable source/report HTTPS double-read passed.

Physical calibration: UNVERIFIED. External finality: HOLD.

**Hegemonic. Diodic. Temporal.**
