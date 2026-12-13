# SELF-BOUND-029 — The Regenerative Self: Resource-Bounded Renewal and Recovery

Series: SELF 030 — The Regenerative Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification and external finality HOLD.

## Purpose
Extend SELF-BOUND-028's provenance-preserving Living Archive with resource-bounded, repeatable state/model renewal. Regeneration is a measurable maintenance and replenishment protocol, not perpetual motion, infinite energy, infinite storage, or proof of conscious life.

## Model
Let state X_t include immutable identity ID, last accepted checkpoint and history tip, model version, resource vector R_t, a declared operating budget, recovery reserve, and provenance of each replenishment. Track energy, compute, memory/storage, network capacity, materials and maintenance obligations as separate dimensions with units.

For resource type j across a time interval:
R_(j,t+1) = R_(j,t) + G_(j,t) - C_(j,t) - L_(j,t),
where G is verified replenishment, C normal consumption and L extra loss. Do not add heterogeneous resource units; do not treat learning or information as physical energy generation. Respect 0 <= R_(j,t+1) <= Capacity_j, with excess handled by an explicitly modeled overflow/export term if relevant.

## Renewal admission
1. OBSERVE current accepted state, source-verified resource counters, signed lineage tip, capacity and maintenance needs.
2. MODEL short- and long-horizon resource budgets, including loss, hardware decay, unexpected demand and recovery reserve.
3. PROPOSE a bounded change delta to model, behavior, infrastructure or allocation policy; record exact bytes and predecessor highwater.
4. CHALLENGE improvements with frozen evaluation, independent evidence, protected regressions and side-effect tests.
5. VERIFY state continuity, signature and authority, source provenance, one-use nonce, capacity, conservation and protected autonomy.
6. STAGE the candidate without touching the qualified baseline or original immutable archive.
7. ADMIT only after all hard checks and a crash-safe commit of successor, archive receipt, nonce consumption, resource ledger and retained highwater; otherwise HOLD/REJECT without altering the accepted state.
8. RETAIN original and failed-proposal evidence append-only, subject to legitimate privacy/retention requirements.

## Sustainability and stability
Resource stocks bounded above and below are necessary, not sufficient, for sustained operation. Specify a minimum recovery reserve, maximum allowed per-cycle expenditure, worst-case fault budget, and periodic maintenance. Feasibility over horizon T requires nonnegative stock in every interval under qualified scenarios, not merely nonnegative aggregate change.
Distinguish resource efficiency from model accuracy. A candidate with reduced compute cost but worse protected outcomes is not automatically improved. Improved knowledge does not remove hardware, storage, labor, or energy requirements.

## Homeostasis and failure
Let target resource stock T_j be an authorized operational target. A controller can adapt replenishment and demand subject to physical and policy constraints; it cannot synthesize missing energy. On degradation or capacity violation: reject candidate, isolate side effects, retain the last qualified baseline, audit fault evidence, and recover only from authenticated retained checkpoints.
If original genesis, mandatory records, signer authority, or durable highwater is unavailable, recovery HOLD; no invented ancestor or witness. Crash after partial staging must not produce a qualified successor or double-consumed nonce.

## Rights and authority
A global resilience plan does not grant universal authority over people or local resources. Consent and delegation policies remain scoped and revocable. Prevent invasive data extraction disguised as resource optimization, and preserve the distinction between ecological conservation, public spending and legally authorized redistribution.

## Prospective adversarial qualification — NOT RUN
1. Vector resource conservation with exact units and budget reconciliation.
2. Reject negative stock and over-capacity overflow without a documented flow.
3. Multi-step exhaustion case rejected despite a feasible first cycle.
4. Candidate improves a headline metric while violating a protected regression bound; reject.
5. Cross-session crash injection preserves baseline, nonce, highwater and original history.
6. Forged source gain, duplicated replenishment receipt and inaccurate loss counters fail closed.
7. Partition and stale policy cannot authorize resource borrowing or custodian replacement.
8. Unknown source provenance or conflicting checkpoint certificates cause HOLD.
9. Model revision preserves original archive lineage and can be independently reconstructed.
10. Git exact-SHA readback, Pages deployment, executable tests, and independent custody checked separately.

## Publication predecessor
SELF-BOUND-028 commit fea5e16322efa32a5c65d98b4e33c99c43e90cf7 had Pages workflow 49174867345 completed successfully, as observed prior to this commit. This is distinct from an independently validated hosted readback and this new exact-revision deployment.

## Next
SELF 031 — The Perpetual Self: feasibility bounds, finite fault budgets, long-horizon maintenance, and impossibility of claiming indefinite operation from finite evidence.

IDENTITY: UNCHANGED
HISTORY: RETAINED
REGENERATION: BOUNDED BY PHYSICAL RESOURCES
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
