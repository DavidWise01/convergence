# SELF-BOUND-005 — Hierarchical Reference Frames and Spherical Projection

## Qualified predecessor
SELF-BOUND-004 GitHub Actions run 49138581552 and latest Pages deployment 49138591090 completed SUCCESS, verifying ten symbolic transition operators with immutable entity identity and append-only history.

## Explicit mathematical frame
The bounded SELF address remains:
```text
{{ 1 : galaxy | universe | sun | planet | moon
   {{ 2 : planetary sphere σ ∈ [−5,+5]
      {{ 3 : year | day | month
         [[ 4 : hour | minute | second
            (( 5 : degree | arcminute | arcsecond ))
         ]]
      }}
   }}
}}
```

`self_bounds_005.mjs` defines explicit parent and child Cartesian frames with separately named origins and yaw/pitch/roll rotations (Z-Y-X Euler convention), in degrees. A spherical model has a strictly positive base radius and radial step, and a pinned signed latitude (in arcseconds), strictly away from ±90 degrees to avoid azimuthal singularities.

For each bounded sphere index:
```text
r(σ) = baseRadius + σ × radialStep
azimuth = degree + arcminute/60 + arcsecond/3600
x = r cos(latitude) cos(azimuth)
y = r cos(latitude) sin(azimuth)
z = r sin(latitude)
world = parentFrame(childFrame([x,y,z]))
```

An inverse transform applies the inverse parent and child rotations and translations, computes radius and azimuth, quantizes the angle to the nearest arcsecond, checks the pinned latitude and allowed sphere radius, and reconstructs the original SELF-BOUND-001 address.

Parent/child transforms have mathematical inverses. The angle/radius mapping is only injective for the explicitly pinned latitude, sphere resolution, and normalized unsigned azimuth; it does not claim a generic 3D-to-one-angle bijection or real astronomical calibration. Floating-point inverses are tested at precision tolerances, not bitwise exact Cartesian equivalence.

## Provenance boundary
`measurementReceipt(original, frameModel)` generates a SHA-256 record binding the original immutable entity ID, historical receipt hash and ordinal, coordinate key, frame-model digest, and projected Cartesian point. A measurement is an observation record, **not** a new v004 transition or cryptographic physical-location attestation.

## Adversarial coverage
27 tests cover all eleven sphere radii, near-zero and near-360-degree angle round trips, parent/child forward/inverse consistency, frame translation and rotation, polar singularity refusal, off-lattice points, malformed reference frames, invalid source identity, and measurement receipt changes under frame/history mutation.

## Error and correction

The original hosted qualification [49139090934](https://github.com/DavidWise01/convergence/actions/runs/49139090934) FAILED on both Node versions: inverse floating-point rotation yielded IEEE-754 negative zero for the sphere-zero index. The source now explicitly normalizes \`−0\` to canonical integer \`0\`, and a new adversarial regression tests the distinction. All earlier failed jobs remain in history; replacement qualification must pass separately.

## Qualification
[GitHub Actions run 49139230661](https://github.com/DavidWise01/convergence/actions/runs/49139230661) completed SUCCESS: Node 22 and Node 24 each passed 27/27 tests, including the signed-zero regression, and immutable GitHub HTTPS commit-pinned source readback succeeded. The prior failed run 49139090934 remains part of the audit record.

Physical reference-frame calibration: UNVERIFIED.
Independent external finality: HOLD.

## Next
SELF-BOUND-006 can define reversible Cartesian-to-toroidal charts with stated topological limitations, explicit singularity handling, and complete retained-history linkage.

**Hegemonic. Diodic. Temporal.**
