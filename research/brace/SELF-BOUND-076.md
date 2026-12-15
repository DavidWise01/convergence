# SELF-BOUND-076 — Mandelbrot → Julia → Einstein–Rosen-inspired tunnel → J-hook → 0

SELF 077. Nested geometry: {{ MANDELBROT [[ JULIA (( ER_TUNNEL )) → J_HOOK → ORIGIN_0 → MANDELBROT ]] }}.

The tunnel is a conceptual visualization of a bridge between two complex-dynamics observation regions; **no Einstein–Rosen wormhole is solved, simulated, or claimed physically traversable**. The J-hook is a deterministic return-to-zero state machine, not spacetime transport.

The graph follows MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT. A complete five-step lap returns to the Mandelbrot entry; origin is visited but cannot change signing authority.

## Custody interlock
The proposal role signs a candidate parent→successor step. The separate admission role signs the exact proposal digest naming the current parent. No amount of traversal advances custody. Competing proposals yield HOLD_COMPETING_SUCCESSORS, and forged signatures and replay are refused.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_076.py -v`

20 synthetic tests cover orbit bounds, each graph edge, repeated loops, no automatic authority, distinct admission, signatures, competing successors and stale parents.

## Limits
In-memory fixture with locally generated synthetic Ed25519 keys, no durable journal or off-host independent custody. External finality HOLD.