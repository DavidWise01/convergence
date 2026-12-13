# SELF-BOUND-027 — The Unifying Self: Composition Without Erasure

Series: SELF 028 — The Unifying Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION; implementation and independent finality HOLD.

## Purpose
Compose individually qualified self models across local, collective, planetary, galactic and epistemic contexts without equating interoperability with forced agreement, global authority, or loss of original lineage.

## Compositional model
U=(S, Interfaces, AuthorityScopes, Histories, Divergences, Invariants).
Each component S_i retains its canonical identity, version, immutable genesis commitment, original signed lineage, and protected local policies.
A composed interface I_ab is a separately versioned, explicit mapping of permitted information and operation types between S_a and S_b. Mere coexistence or common data format does not grant write authority.

## Composition conditions
For C(S_a,S_b):
1. Verify each independent origin, exact predecessor chain, retained highwater, signatures, revocation and version pins.
2. Authenticate both interface endpoints and bind the transformation to exact source/target frame and units.
3. Preserve distinct identity identifiers. Never merge two distinct identities solely because names, UUID display strings, models or measurements match.
4. Compose permitted operations only within the intersection of applicable authority restrictions, consent, privacy and delegation bounds.
5. Record cross-domain origin, permission, causal dependencies, source uncertainty, and whether data was translated or transformed lossily.
6. Preserve incompatible hypotheses, competing checkpoint certificates and minority dissent as distinct qualified records.
7. Refuse unauthorized actions; HOLD incomplete evidence, incompatible semantics, conflicting mandatory invariants, or unresolved forks.
8. Require a crash-safe, one-use guarded admission transaction before any accepted shared state is mutated; append the decision and evidence without rewriting origin history.

## What can be unified?
- An observational schema, if frame, units, provenance and uncertainty can be translated and verified.
- A knowledge claim as an explicitly conditional inference with model/epoch attached.
- A joint action only if all affected domains grant the necessary capability and the appropriate quorum is qualified.
- A shared history index as a *reference graph* to independently retained original ledgers; not a fabricated single history.
Not automatically unifiable: protected individual state, incompatible causal histories, distinct original identities, unauthorized foreign permissions, or unresolved contested truth claims.

## Algebraic properties to test, not assume
- Identity-preserving embedding of each source into the composition.
- Reversibility of a frame interface where it is claimed and defined.
- Determinism of canonical serialization and source digests.
- Associativity of independent data-only merges under proven non-conflicting schema and policies; order-dependent operations require explicit ordering and cannot be presumed associative.
- Idempotence for repeated authenticated import of the same nonce and evidence.
- Conflict retention rather than last-writer-wins overwriting.
A disjoint union of source histories can preserve provenance more safely than collapsing them into one global chronological sequence.

## Decision rule
ACCEPT only when source authenticity, semantic compatibility, local authority, consent, evidence and durable admission all qualify.
REJECT a proven invalid signature, unauthorized write, revoked delegated permission, or replay.
HOLD unknown lineage, ambiguous mapping, unresolved qualified fork, nonconvergent policy conflict, or insufficient independent evidence.
A numeric consensus score does not supersede protected refusal.

## Prospective adversarial tests — NOT EXECUTED
1. Two valid evidence domains compose with retained distinct ancestry.
2. An unqualified component cannot pass merely because its partner is qualified.
3. Noninvertible frame conversion cannot be advertised as reversible.
4. Duplicate import is idempotent and no second credit is granted.
5. Reordering overlapping authority operations does not silently change the accepted outcome.
6. Competing signed histories are preserved with HOLD, not silently erased.
7. Revoked or stale authorization cannot become valid through recursive wrapping.
8. Crash/recovery preserves all original lineage and one-use consumption.
9. Execution/CI tests, Git exact-SHA readback, Pages exact-SHA deployment and external custody are separate gates.

## Next
SELF 029 — The Living Archive: durable versioned references to multiple original histories with authenticated renewal and legally appropriate retention, privacy and redaction controls.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
REFUSAL: RETAINED
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
