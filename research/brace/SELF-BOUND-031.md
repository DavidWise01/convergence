# SELF-BOUND-031 — The Convergent Self: Qualification-Preserving Composition

Series: SELF 032 — The Convergent Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable tests, independent custody and hosted exact-revision readback HOLD.

## Scope and model

Compose prior SELF models into a typed, provenance-preserving qualification framework without claiming the components have been implemented or that mathematical compatibility implies empirical convergence.

C = (Identity, Frames, Transformations, Agents, Authority, Evidence, Archive, Resources, Invariants, Divergence).

The symbolic triad i=-1 (hydrogen/generation), id=0 (oxygen/balance), sid=+1 (nitrogen/constraint) is an architectural metaphor. It does not assert physical QCD charge equivalence or chemically realizable processes.

## Qualification-preserving composition

Given accepted composite C_n and proposed delta_n, define C_(n+1)=C_n ⊕ delta_n only when predicate Q(C_n,delta_n,E_n,Phi) passes and an authorized durable transaction commits; otherwise C_(n+1)=C_n. E_n contains independently acquired evidence with original source lineage, and Phi is a protected, versioned invariant set fixed before candidate evaluation. Neither candidate nor integration layer may modify its own acceptance rules during admission.

A composed component must preserve exact source genesis digest, independent accepted highwater, frame semantics, original bytes, signer authority, one-use challenge consumption, and all applicable privacy and refusal policies. A cross-system reference graph is preferable to flattening distinct origins into a fictitious singular history.

## Mandatory subsystem gates

- Geometry: valid chart domains, explicit seams, known frame versions, reversible transforms where claimed, canonical signed zero.
- Reflection: source provenance tracked; mirrors do not count as independent witnesses.
- Epistemics: frozen held-out evaluation, uncertainty, calibration and alternative hypotheses retained; speculation never promoted to observation by internal consensus.
- Custody: authenticated genesis, enrolled issuer authority, predecessor continuity, durable highwater, replay resistance, independent readback and conflict-safe succession.
- Federation: explicit trust domains, quorum protocol assumptions, local consent, revocation and right to refuse protected operations.
- Resources: dimensionally correct stock/flow accounting, capacity limits, recovery budgets and finite horizons; no indefinite operation claim.
- Archive: append-only historical commitments subject to authorized privacy retention/redaction policies; byte-exact recovery where legally and technically possible.
- Integration: provenance-preserving interfaces and permissions, no unilateral overwrite, qualified atomic admission and audit receipt.

## Divergence

Conflicting signed checkpoint successors, competing evidence models, and dissenting governance outcomes are preserved as individually identifiable records. A model may prove internally consistent while conflicting with another valid model under differing assumptions. If no preauthorized resolution policy and independent evidence can settle a contradiction, return HOLD rather than inventing unity. REJECT proven unauthorized action, altered historical source, replay, or prohibited privilege escalation.

## Observable qualification states

DESIGNED: document/source has passed exact Git source readback.
IMPLEMENTED: executable system is built and inspectable.
TESTED: named tests passed on an exact commit under recorded environment.
PUBLISHED: exact commit's GitHub Pages deployment completed and the hosted artifact was independently read back.
CUSTODY-QUALIFIED: independent origins and original historical highwater authenticated across durable sessions.

None of these statuses implies the next.

## Required tests — NOT EXECUTED

1. Typed composite preserves distinct identities and source digests across systems.
2. Invalid geometric chart fails without modifying accepted composite.
3. Duplicate mirrored provenance does not reach independent-witness quorum.
4. Improved headline prediction with poor held-out calibration rejects.
5. Revoked authority, stale predecessor or replayed nonce rejects.
6. Conflicting qualified fork remains HOLD with both branches retained.
7. Unfunded resource plan and exhausted recovery reserve reject.
8. Crash injection preserves last accepted composite and one-use consumption.
9. Authenticated archived record survives qualified successor migration byte-for-byte where retention rules permit.
10. Each subsystem reports its exact test evidence without inherited PASS from another subsystem.

## Predecessor publication

SELF-BOUND-030 commit 1a104ad602d7b7fa53eaba9bc6f98317e3618099 was associated with GitHub Pages run 49176659043, observed completed with success. This does not prove this new specification's hosted readback.

## Next

SELF 033 — The Recursive Convergence: repeat integration qualification across generations while actively measuring regressions, conflicts, resource ceilings and evidence independence.

IDENTITY: UNCHANGED
HISTORY: RETAINED
DIVERGENCE: PRESERVED
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
