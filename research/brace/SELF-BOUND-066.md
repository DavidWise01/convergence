# SELF-BOUND-066 — Josephson Bifurcation Bridge

SELF 067 · December 14, 2026.

## Purpose
Preserve signed historical disagreement even when phase observations agree. Numeric coherence is not signing authority.

## Technical contract
- Calculate ideal DC Josephson current `I = Ic * sin(phase)` from finite signed test inputs; this is a mathematical model, not a measured quantum effect.
- Verify Ed25519 signatures against separately supplied synthetic public-key pins and check SHA-256 of the original source bytes.
- Append canonical signed records to a SQLite SHA-256 predecessor chain and reopen to reverify.
- Retain competing authenticated historical tips, highwater or epochs under `HOLD_CONFLICT`; do not promote a preferred branch.
- Refuse duplicate signed records, forged signatures, invalid phases, unknown signers, and altered source bytes.
- A separately held `{count,tip}` pin detects truncated histories. A co-compromised pin is not protected.
- Distinct fixture keys are not evidence of distinct independently governed operators.

## Execution
`python -W error::ResourceWarning -m unittest research/brace/self_bound_066.py -v`

Local fixture result: 20/20 tests passed after fixing resource warnings. Exact committed CI must qualify this independently.

## Limits
No real quantum sensing, external independent custody, power-loss durability, identity enrollment, or production finality is established.

INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
