# SELF-BOUND-010 — The Evolving Self: Bounded Progress and Cycle Qualification

Series: SELF 011 — The Evolving Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION; NO EXECUTABLE QUALIFICATION CLAIMED

## Core definition
Identity remains immutable while an accepted state evolves by guarded proposals. For state S_n and proposal D_n, the next state is F(S_n,D_n) only if evidence-backed checks and the durable admission gate succeed; otherwise S_(n+1)=S_n. Every attempt (including rejection) appends a receipt to history.

The three logical roles are i=proposer, sid=adversarial challenge, id=verification/reflection. They do not imply independent witness domains. The external source provenance must be verified independently.

## Progress objective
Define a fixed, externally specified evaluation suite E with score J_E(S), together with mandatory safety/invariant predicates I(S). A candidate may be accepted only when:
- I(S_candidate) is true and all hard bounds hold.
- Its evaluation provenance is not produced solely by the candidate being evaluated.
- J_E(S_candidate) >= J_E(S_n) + delta_min on frozen, held-out evaluation, or it satisfies a separately authorized non-scalar improvement order.
- No protected regression metric worsens beyond its declared tolerance.
- Commit, challenge consumption, predecessor binding, and append-only receipt succeed atomically.
A higher score on a mutable or self-selected test set is not sufficient evidence of improvement.

## Long-run detection
Retain cryptographic digests of canonically encoded accepted states and their test-suite versions.
- FIXED POINT: identical accepted state recurs after a proposed no-op; no progress credit.
- CYCLE: a previously accepted digest reappears in the lineage; stop automatic admission and request examination, even when intermediate scores fluctuate.
- STAGNATION: no qualified progress through a specified window; stop rather than repeatedly re-labeling attempts as improvement.
- REGRESSION: score or protected metric failure; reject candidate.
- DIVERGENCE: cost, depth, latency, or resource budget exceeded; reject candidate.
- PROGRESS: newly admitted state meets objective margin, invariants, and independent held-out checks.
Digest equality can prove byte-level equality under the digest assumption but not semantic equivalence; oscillations in distinct encodings require explicit equivalence/cycle tests.

## Reproducible acceptance record
Store proposal digest, parent state digest, identity_id, frozen evaluation version, configuration, seed (where applicable), challenge digest, source-provenance identifiers, independent witness receipts where available, result metrics, resource usage, decision code, and successor digest. Canonicalize signed zero where applicable. Do not use a geometric float tolerance as a replacement for exact archive digests.

## Fail closed
Stale frame versions, deleted predecessor receipts, mismatched checksums, duplicate challenge use, missing independent evidence, test contamination, non-finite values, and insufficient resources result in HOLD/REJECT without admitted state mutation. External finality remains HOLD until source/readback, CI, durable custody, and hosted publication are demonstrated for the relevant exact revisions.

## Required qualification tests (not yet executed)
1. Bounded strict improvement admitted; preserved identity and immutable prior receipt bytes.
2. Same state digest and no-op proposal receive no improvement credit.
3. A-B-A three-stage cycle detected on canonical state digest.
4. Regressive candidate rejected; no mutation to accepted state.
5. Candidate-driven benchmark tampering rejected using frozen suite version.
6. Interrupted commit or stale highwater cannot result in an admitted successor.
7. Duplicate/fabricated witness evidence cannot qualify independent origin.
8. Resource-limit overrun and non-finite values stop safely.

## Next
SELF 012 — The Persistent Self: checkpoint recovery, retained ancestry, durable witness succession, replay-resistant progress.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
