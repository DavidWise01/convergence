# SELF-BOUND-069 — Mandelbrot Historical Boundary

SELF 070. Bounded Mandelbrot iteration is observational only: mathematical escape, nonescape and computational expansion never create signing authority or advance retained signed highwater.

The verifier uses two synthetic Ed25519 witness identities, an append-only SQLite hash chain and an externally supplied retained pin. Distinct signed tips or highwater yield HOLD_CONFLICT even when the mathematical trajectories agree. A single witness yields HOLD_MISSING_WITNESS. Truncation against the retained pin yields HOLD_PIN_MISMATCH.

Run: `python -W error::ResourceWarning -m unittest research/brace/self_bound_069.py -v`.

This is a synthetic qualification, not independent custody, physical crash recovery, or external finality.