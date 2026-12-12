# BRACE v54 — Immutable Recovery Original Candidate Qualification

## Read-only implementation
`verifyRecoveryOriginalsV54` requires a caller-retained registry tip, local tip, epoch, predecessor and ceremony challenge. It double-fetches two distinct HTTPS recovery-original sources, requires exact independently supplied SHA-256 source pins, verifies two distinct Ed25519 keys, and checks canonical signed statements against the caller's pins. Each statement claims a retained digest equal to a recovered digest. Claimed equality is not physical recovery evidence.

Tests exercise missing source, duplicate roots/host, changed highwater, stale challenge, wrong epoch/predecessor, forged signature, altered bytes, and synthetic-transport gating.

## Boundary status
- v54 code and 13 authored tests: COMMITTED.
- Node 22/24 GitHub CI: PENDING until observed.
- Live independently administered recovery originals: NOT ENROLLED.
- Independent legal identity and control: UNVERIFIED.
- Off-host retention: UNVERIFIED.
- Actual power-cycle/cold-start recovery: UNVERIFIED.
- Durable externally consumed one-use challenge: UNVERIFIED.
- External finality: HOLD.

## v55 prerequisite
Demand an independently witnessed ceremony with hardware identities, independently retained originals and digest pins, an externally preserved consumption registry, and a fresh-process post-restart readback. No source-level simulation may mark physical recovery PASS.

Hegemonic. Diodic. Temporal.
