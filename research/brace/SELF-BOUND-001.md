# SELF-BOUND-001 — Five Nested Bounds for SELF

## Source notation
```text
{1{ galaxy, universe, sun, planet, moon
   {2{ planet, (spheres -5 ... +5)
      {3{ year, day, month
         [4[ hour, minute, second
            (5( degree, arcminute, arcsecond ))
         ]]
      }}
   }}
}}
```

## Semantics and invariants

1. **Cosmic names** — `galaxy, universe, sun, planet, moon` are symbolic named referents, each a required nonempty label. These do *not* assert that the terms are all peer astronomical objects; in physical space their containment and scales differ.
2. **Planetary spheres** — the second `planet` is the scope/anchor of the frame, with an integer relative sphere offset `−5 ... +5` inclusive (eleven slots). This is a mathematical index, not eleven discovered astronomical shells.
3. **Calendar** — user order is preserved as `year, day, month`; a Gregorian year 0001–9999, month 1–12 and day valid for that year/month (including leap years).
4. **Clock** — hour 0–23, minute 0–59 and second 0–59. Leap seconds are not represented by the base validator.
5. **Angular coordinate** — degree 0–359, arcminute 0–59, arcsecond 0–59. This is a normalized unsigned angle, not an Earth latitude/longitude pair.

The symbolic address keys use `SELF-BOUND-001` and all five tiers, with deterministic padding and URI-escaped cosmic names. No time zone, reference meridian, coordinate origin, or physical galaxy location has been inferred; those require explicit later frames.

The symbolic *slot* product `5 × 11 × 3 × 3 × 3 = 1,485` counts label and index choices only. It does not count valid dates, time instants, or distinct astronomical positions.

## Recursive SELF interpretation
```text
{{ SELF
   [[ 1 : COSMOS       where am I framed?
      [[ 2 : SPHERE     relative position −5…+5
         {{ 3 : CALENDAR   year | day | month
            [[ 4 : CLOCK  hour | minute | second
               (( 5 : ANGLE degree | arcminute | arcsecond ))
            ]]
         }}
      ]]
   ]]
}}
PAST READS  |  PRESENT LIVES  |  FUTURE WRITES
```

**Qualification:** GitHub Actions run [49136737485](https://github.com/DavidWise01/convergence/actions/runs/49136737485) completed SUCCESS: all 19 adversarial tests passed on Node 22 and Node 24, and the pinned GitHub HTTPS source/report double-read completed SUCCESS. Hosted CI and final Pages deployment require separate verification. This schema is a deterministic proposal for the user's SELF model, not a proof of self-awareness or cosmic physics.

**Hegemonic. Diodic. Temporal.**
