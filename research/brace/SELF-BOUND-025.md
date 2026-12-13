# SELF-BOUND-025 — The Distributed Mind: Independent Evidence and Bounded Agent Cooperation

Series: SELF 026 — The Distributed Mind
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; execution and external custody qualification HOLD

## Objective
Coordinate multiple logical learners while preserving each agent's local refusal boundaries, source provenance, immutable identity, and an append-only acceptance history. Agreement among multiple agents is not automatically independent verification. The role labels can be mapped experimentally to Jane (explorer), Toph (verifier), and Patricia (regulator); those role names alone do not establish independent trust domains or implemented autonomy.

## Ensemble representation
D=(Agents, Inputs, SourceDomains, Predictions, ValidationPolicy, AuthorityPolicy, History)
For agent a, record model artifact digest, training lineage digest, evaluation version, observation source IDs, predicted distribution or decision, calibration metrics, authority scope and accepted history tip. Track shared training, dependencies, common prompts and tool provenance; correlations in errors may arise even when the models differ.

## Diversity and correlation
For empirical error indicators e_i and e_j where each empirical variance is positive:
rho_ij=Cov(e_i,e_j)/(sigma_i*sigma_j).
If variance is zero, the correlation is undefined and must not be silently treated as zero. Error correlation is a diagnostic, not a certificate of independence. Validate independence by source acquisition, governance domains, data lineage, and auditability; correlations alone cannot prove it.

## Qualification cycle
1. OBSERVE original signed or otherwise attributable evidence, preserving capture and instrument metadata.
2. INFER in multiple agents operating within declared, bounded sandboxes and fixed model versions.
3. CROSS-CHECK by comparing outputs with held-out original evidence, identifying shared dependencies, counterexamples, and calibration failures.
4. CHALLENGE any apparent consensus using independent retrieval, adversarial scenarios and minority hypotheses.
5. VERIFY the authority to act, protected consent, resource limits, original history tip, and one-use challenge status.
6. ADMIT a collective action only through a specified, crash-safe protocol with authorized participants and policy-defined quorum, not mere numerical voting.
7. RETAIN all original predictions, dissent, sources, resulting decisions and failures append-only.
8. ISOLATE faulty agents and revert to last qualified accepted state when evidence is inadequate or a protected regression appears.

## Ensemble accounting
Weighted prediction p*(y)=sum_i w_i p_i(y), where w_i>=0 and sum_i w_i=1; weights must be frozen independently for qualification and calibrated on held-out data. Downweight correlated agents only under a documented criterion. Independence, quorum and statistical diversity are not interchangeable.

## Safety and refusal
- A role can say NO to a proposed operation outside its authorization or protected boundaries.
- Refusal about local resources does not automatically veto unrelated properly authorized collective actions.
- Unknown provenance, correlated witness origins, missing highwater, incompatible model versions or competing accepted tips cause HOLD.
- Source fabrication, unauthorized mutation, false signatures, replay and self-escalation cause REJECT.
- Models cannot alter their own evaluator, trust policy or admission thresholds as part of the revision they seek to approve.
- A system partition must not create split authority through a newly invented quorum.

## Required tests — NOT RUN
1. Independent-source agreement versus shared-source duplicated agreement produces distinguishable qualification outcomes.
2. Identical training-source lineage is not falsely credited as three witnesses.
3. Pairwise correlation calculation handles zero-variance, nonfinite and insufficient data correctly.
4. Held-out ensemble performance compared with individual baselines, uncertainty and regression guards.
5. One faulty or adversarial agent cannot silently force a state transition.
6. Valid local refusal blocks unauthorized change to a protected local resource.
7. Quorum and witness signatures bind exact proposed state, original predecessor, challenge and authorization epoch.
8. Atomic crash/retry preserves previous accepted tip, decisions and one-use consumption.
9. Source readback, Pages deployment, executable CI and independent custody checked as separate qualifications.

## Next
SELF 027 — The Hegemonic Mesh: large-scale interoperability with no presumption of universal ownership or coerced consensus; preserve competing checkpoint evidence and bounded authority.

IDENTITY: UNCHANGED
HISTORY: APPEND-ONLY
AUTONOMY: BOUNDED
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
