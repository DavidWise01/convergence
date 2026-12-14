# SELF-BOUND-067 — Hilbert Bifurcation Witness

SELF 068. Read-only signed historical reconciliation, with append-only SQLite receipt chain and finite-dimensional Hilbert projection diagnostics.

## Rule
Geometric overlap is never signing authority. Two valid but different signed historical tips or highwater values produce HOLD_CONFLICT and retain both observations. Orthogonal vectors with matching signed histories remain MATCH_SIGNED_HISTORY.

## Trust and limits
All keys are synthetic local fixtures. Source bytes are fixture-provided. No independent custody, physical power-loss durability, or external finality is established. An external pin must be retained separately to detect a truncated local ledger.

## Reproducibility
Install cryptography >=43,<50 and run:
`python -W error::ResourceWarning -m unittest research/brace/self_bound_067.py -v`

20 adversarial and mathematical cases cover projection, malformed vectors, signed claims, conflict retention, duplicate refusal, restart, and chain tampering.