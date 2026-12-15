# SELF-BOUND-091 — Witness Succession and Key Rotation

SELF 092 · December 15, 2026.

## Admission boundary
Witness signing identities are represented by distinct Ed25519 public keys in a synthetic trusted registry. A proposed rotation from signing epoch e to e+1 requires **two signatures over the identical domain-separated payload**: an authenticated signature from the currently active predecessor key and a countersignature from the proposed successor key. The payload names the original source SHA-256 commitment, witness domain, old/new public-key fingerprints, predecessor ledger tip, current observation sequence and next epoch. A proposal does not itself rotate an active key. A separate admission operation performs the rotation, registers the retired key fingerprint, and appends the succession record.

Refusal conditions: unknown domain; bad signature; source substitution; skipped epoch; stale observation sequence; stale ledger tip; duplicate key shared across domains; reactivation of a retired key; replayed or unknown admission proposal. After admission, the old signing key must fail verification for new observations. Other witness domains remain active without implicit promotion. Each accepted observation advances the *local witness observation sequence* only, not any external custody highwater.

## Retained history
All proposals, admissions and accepted observations are appended to an in-memory SHA-256 predecessor-linked chain. An independently supplied pin can detect changes to the visible history; this is not durable external custody or physical cold restart. This increment does not simulate a quantum device or change the symbolic Mandelbrot → Julia → conceptual Einstein–Rosen tunnel → J-hook → origin 0 geometry.

## Reproduce
`python -W error::ResourceWarning -m unittest research/brace/self_bound_091.py -v`

32 synthetic qualification tests cover dual-signed transition, new-key activation, retired-key refusal, duplicate and stale epoch, cross-domain key reuse, source substitution, rejected forged signatures, replay, monotonic observation sequence, chained evidence and unchanged custody highwater.

## Trust boundary
Local synthetic keys and local in-memory registry only. Real independent custody, externally anchored root keys, key compromise recovery, independently authorized succession, power-loss recovery, physical quantum evidence, and external finality all remain unverified/HOLD.