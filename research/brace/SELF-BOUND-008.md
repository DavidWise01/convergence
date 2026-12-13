# SELF-BOUND-008 — The Reflected Self: Triple Coherence and Independent Witnesses

Series: SELF 009 — The Reflected Self
Date: 2026-12-13
Status: SPECIFICATION ONLY; implementation, executable tests, Pages deployment, and external finality require separate verification.

## The three roles

- `i` (self): produces an observation, proposal, or claim.
- `sid` (shadow): constructs a deliberately adversarial interpretation, negation, or counterexample of the claim.
- `id` (reflection): compares the original and challenge with explicit evidence and provenance.

These names describe logical roles, not proof of autonomous consciousness or independent identities. The shadow and reflection may execute in one process, so they must not be counted as separate independent witnesses merely because they occupy different roles.

## Formal reflection

For `psi` in `L^2(R)`, define parity `(R psi)(x)=psi(-x)`. Then `R^2=I` and `R` is unitary. On the Schwartz domain, `R P R = -P` and `R Q R = -Q` for `P psi=x psi` and `Q psi=-i zeta d psi/dx`. This is a parity model, not an identification of psychological shadow with a physical parity operation.

## Adversarial reflection workflow

1. RECEIVE: bind proposed observation to `identity_id`, original input digest, source witness ID, frame version, and history tip.
2. SHADOW: derive at least one falsifiable alternative interpretation or counterexample, keeping its derivation linked to the original.
3. REFLECT: normalize into a common comparison frame and compare both versions with retained source data.
4. INVERT: when applicable, check reflection involution `R(R(x))=x` exactly for discrete representations or within explicitly declared tolerance for numerical geometry.
5. COMPARE: require independent external readback of the source or a separate trust domain before granting independent-witness credit.
6. ACCEPT only when all invariants, test predicates, provenance and admissibility requirements hold.
7. REJECT or HOLD on contradiction, noninvertible charts, stale frame pins, insufficient evidence, conflicting witnesses, or missing history.

## Non-negotiable invariants

- Immutable identity: no chart conversion or reflection changes the `identity_id`.
- Append-only history: rejected attempts are recorded without rewriting earlier accepted receipts.
- No source laundering: derived reflections cannot manufacture independent witness provenance.
- Version binding: compare against retained frame versions; fail closed on missing or stale originals.
- Exactness: use bytes/digests for archival identity and explicit floating-point tolerances only for numerical geometry.
- One-use challenge consumption and retained highwater require their own qualified persistent implementations; this spec does not assume those capabilities exist.

## Required tests (not yet run)

- `R^2 psi = psi` for finite test functions, including odd/even cases.
- Parity sign reversal for position and momentum on a documented discrete approximation.
- Original / inverse / double-inverse frames with exact version binding.
- A mirrored false claim is rejected despite apparent self-consistency.
- Spoofed independent witness and duplicate source are denied external-credit.
- Stale highwater, missing original input, non-finite geometry, and conflicting historical tips fail closed.
- Rejection appends a receipt and does not mutate prior identity or history.
- Git source readback, CI qualification, Pages publication, and hosted external readback are independently checked on the exact SHA.

## Next

SELF 010 — The Integrated Self. Combine proposals, challenge cases, and reflection evidence into bounded change admission; no untested recursive self-modification.

IDENTITY: unchanged
HISTORY: retained
EXTERNAL FINALITY: HOLD
