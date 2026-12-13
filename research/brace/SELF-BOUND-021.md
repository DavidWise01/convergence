# SELF-BOUND-021 — The Galactic Self: Causal Histories Under Relativistic Delay

Series: SELF 022 — The Galactic Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; NO EXECUTABLE QUALIFICATION OR EXTERNAL FINALITY CLAIMED.

## Purpose
Extend SELF-BOUND-020 planetary evidence coordination to physically separated worlds and habitats, with finite signal propagation speed, independent clocks, partial event orders, partitions, and long-lived custody chains. No interstellar federation, faster-than-light communication, global clock, or real-world galactic deployment is asserted.

## Model and clocks
G=(Worlds, Identities, Frames, Clocks, Evidence, Authorities, Histories, CoordinationPolicies).
Each event includes a signed source-local timestamp, local clock ID, epoch/uncertainty, immutable event digest, causal parent digests, frame/version, origin identity and permission, original historical checkpoint tip, and claimed observation source. Clocks and frame conversions require declared uncertainty, units, and calibration history.

For two inertial reference frames, the special-relativistic dilation factor is gamma=1/sqrt(1-v^2/c^2), with proper time tau measured along a clock worldline. Never use this scalar formula as a universal conversion across arbitrary accelerated or gravitational environments. Where necessary, use a specified relativistic spacetime model and worldline-dependent conversion.

## Causal ordering
Define e_a -> e_b if e_a is an authenticated declared causal parent of e_b, or if a verified transitive chain exists. Local sequence ordinals and Lamport-style logical clocks aid ordering but cannot prove an unreported physical causal relation. Lack of a verified path leaves events incomparable, not automatically simultaneous in any physical frame. Reject causal cycles, altered ancestry, nonce replay, fabricated clocks, and non-finite time coordinates.

## Interworld evidence transfer
1. CREATE source event, bind to immutable identity, original genesis and local accepted highwater.
2. SIGN canonical, domain-separated payload including original evidence bytes/digests and causal parents.
3. TRANSMIT via delay/disruption-tolerant transport; allow buffering, retransmission, and out-of-order arrival.
4. RECEIVE and verify source authority, signatures, retained original history, clocks/frame metadata, and source witness provenance.
5. TEST action freshness against the receiving authority's policy. A valid old observation may be archived without authorizing present action.
6. RETAIN missing-ancestor arrivals as UNADMITTED until required parents are recovered and independently authenticated.
7. APPLY only qualified, locally authorized and consent-compatible actions through atomic durable acceptance and one-use challenge consumption.
8. RECORD corrections by new append-only events; no rewritten original timestamp or event order.

## Interworld consensus limitation
A distant federation cannot promise instant agreement. In a fully asynchronous network with crash faults, deterministic consensus cannot guarantee both safety and termination under all possible executions (FLP setting). Select explicit synchrony, failure detector, randomized, or quorum assumptions for any proposed consensus implementation, and document them. No protocol should claim universal immediate finality. Partitions without a qualified commit quorum HOLD shared commitments; local permitted operations may continue.

## Resources and agency
Interworld energy, material and data exchange requires source and destination ledgers with transfer time, transport losses, custody, legal authorization, and separate units. Knowledge sharing and acknowledgments do not permit one world to modify another's identity, protected state or authority. Emergency conditions do not by themselves create limitless extraterritorial permissions.

## Safety invariants
- Identity unchanged and original history append-only.
- Causal provenance and source-clock uncertainty retained intact.
- No false conversion of distant event time to universal present.
- No delayed command admitted after scope, authorization or nonce expiry.
- No mirror counted as an independent witness.
- No fork resolved solely by freshest wall-clock timestamp.
- No unauthorized mutation of remote state or silent replacement of ancestor evidence.

## Prospective qualification tests — NOT RUN
1. Out-of-order delivery preserves verified causal DAG and identical original receipts.
2. Missing causal parent causes HOLD, then admission only after authentic parent retrieval.
3. Tampered time metadata, source authority and causal predecessor are rejected.
4. Expired remote command is archived as evidence but not executed.
5. Replay, duplicate delivery and retry after crash are idempotent.
6. Two partitions form conflicting proposals, but cannot produce two accepted qualified tips under the declared quorum assumptions.
7. Signed history, authority and challenge consumption survive restart and retained highwater readback.
8. Spatial frame changes and proper-time calculations preserve declared model, units and error bounds.
9. Git source readback, Pages exact revision deployment, executable CI and independent custody remain separate checks.

## Next
SELF 023 — The Cosmic Continuum: universe-scale causal boundaries, cosmological clocks, horizons, and evidence limits. Speculative multiverse structures must not be conflated with observationally established cosmology.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
CAUSE AND TIME: EXPLICITLY MODELED
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
