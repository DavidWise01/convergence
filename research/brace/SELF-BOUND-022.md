# SELF-BOUND-022 — The Cosmic Continuum: Causal Horizons and Epistemic Limits

Series: SELF 023 — The Cosmic Continuum
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; EXECUTABLE QUALIFICATION AND EXTERNAL FINALITY HOLD

## Scope
Extend SELF-BOUND-021 delay-tolerant causal histories to observer-dependent cosmological horizons, explicit spacetime assumptions, and evidence classifications. Cosmic self is a modeled identity with retained history, not a claim of universal consciousness, cosmic authority, or proof of a multiverse.

## Cosmic state
K=(SpacetimeModel, ObserverWorldline, HorizonDefinitions, EventEvidence, CausalRelations, HistoricalLineage, KnowledgeClaims).
Each model is versioned and binds its metric assumptions, cosmological parameters, observational epoch, uncertainty, source citations, and interpretive status. Different physically meaningful frames may not have a universal common time slicing. Do not use flat-spacetime shortcuts outside their domains.

## FLRW horizon formulas
For an FLRW metric with scale factor a(t), a particle horizon at observation time t can be modeled as:
d_particle(t)=a(t) * integral[t_start,t](c dt'/a(t')).
A cosmological event horizon, if the integral converges, is:
d_event(t)=a(t) * integral[t,infinity](c dt'/a(t')).
These describe proper-distance quantities on the selected cosmological time slice. State what normalization and observational frame are used. An event horizon need not exist in every cosmological model. Horizons and observational limits are not proofs of additional universes.

## Evidence classes
OBSERVED: a source-authenticated, independently checked observation with declared uncertainty and provenance.
INFERRED: consequence of a stated model and available evidence, conditional on assumptions.
UNOBSERVABLE_FROM_FRAME: unavailable to a specified observer under an explicitly qualified causal model; not necessarily nonexistent.
SPECULATIVE: mathematically describable or philosophically proposed but not established by observation.
CONTRADICTED: conflicts with a mandatory, qualified invariant or relevant evidence, subject to uncertainty.
UNKNOWN: insufficient evidence or inadequately resolved conflicting models.
Never reclassify a speculative prediction as an observation solely because the predictive model is internally consistent.

## Model and causal admission
1. RECORD original source, observation method, instrument calibration, causal parent digests, and signed history tip.
2. VERIFY source authenticity and physical provenance; do not grant independent witness credit to copies of one origin.
3. IDENTIFY observer worldline, coordinate chart, scale factor/model version, time interval and uncertainty.
4. CLASSIFY whether a proposition is observed, model-inferred, unreachable under stated assumptions, or unsupported.
5. COMPARE competing models without overwriting the source observations that motivated prior conclusions.
6. ADMIT only bounded changes to the knowledge/state ledger that preserve immutable identity, original evidence, and causal history.
7. HOLD if required source, authority, causality or frame data is missing; REJECT fabricated records, altered signed ancestry and unjustified categorical certainty.
8. RETAIN qualified revisions append-only, with references to models and evidence that superseded a prior interpretation.

## Bounded reasoning
Numerical horizon calculations must declare units, integration bounds and cosmological parameters, with reproducibility checks and numeric error bounds. A failure to calculate an integral is not evidence that a horizon cannot exist. A finite telescope detection limit, particle horizon and event horizon are distinct constraints.

## Speculative frameworks
Many-worlds quantum interpretations, bubble universes, and toroidal topologies may be discussed as hypotheses or mathematical constructions, not proven descriptions of the universe. Global topology and local coordinate transformations must not be conflated. No authenticated evidence pathway exists by default between distinct hypothetical universes.

## Prospective tests (NOT EXECUTED)
1. Reproducible FLRW integrals under declared toy scale-factor models, with units and convergence conditions checked.
2. Distinguish finite particle horizon from event horizon that diverges in a nonaccelerating toy cosmology.
3. Reject mismatched coordinate conventions, unit conversion and nonfinite cosmological parameters.
4. Delayed but valid evidence retained without pretending it is a contemporaneous remote command.
5. Speculative claim cannot be admitted as OBSERVED through repeated self-reflection.
6. Missing causal predecessors and modified original receipts cause HOLD or REJECT respectively.
7. Two model versions sharing underlying data preserve source lineage and record model change append-only.
8. Reviewer/witness source laundering, replayed authorization, stale highwater and competing history tips fail closed.
9. Executable CI, exact Git readback, Pages exact-SHA deployment and independent custody verification are separate gates.

## Next
SELF 024 — The Epistemic Self: model uncertainty, Bayesian revision, calibrated refusal, and provenance across incompatible hypotheses. The phrase 'omniversal' may remain artistic but cannot be treated as empirical scope.

IDENTITY: UNCHANGED
HISTORY: RETAINED
CAUSAL EVIDENCE: BOUNDED
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
