# SELF-BOUND-024 — The Recursive Knower: Verified Meta-Learning and Calibration Preservation

Series: SELF 025 — The Recursive Knower
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY. Executable qualification not established.

## Purpose
Admit a revision to a knowledge model only if independently held-out evidence shows a meaningful improvement under frozen rules. Correcting an answer on known data is not proof of generalizable self-improvement. The modeled self has an immutable identity, bounded authority and append-only history; no subjective consciousness is claimed.

## State and proposal
At cycle n, accepted K_n consists of immutable model artifact bytes/digest, schema, authority epoch, evidence/provenance ledger tip, evaluation policy version and all qualified historical receipts. Proposal delta_n includes candidate artifact digest, affected model surface, source training corpus commitments, change rationale, budget and original highwater. Candidate runs in a sandbox without permission to edit its own evaluator, held-out data, authorization or original evidence.

## Qualification predicates
1. AUTHORITY: issuer and delegate permission covers this mutation surface, resource budget, and evaluation policy.
2. VALIDITY: candidate is parseable, deterministic where required, within cost, privacy, and security bounds; no hidden side effects.
3. SEPARATION: training, tuning, calibration and held-out evaluation sets have declared provenance and non-overlap. Time/data leakage and duplicate source laundering fail closed.
4. EVALUATION: an independently fixed scoring rule and confidence criterion determine a minimum significant improvement; for binary outcomes, Brier = mean((p-y)^2), lower being better. Also retain reliability bins and protected subgroup/regression metrics as permitted by privacy policy. A single apparent improvement must not erase a protected regression.
5. CALIBRATION: compare empirical confidence alignment on fresh held-out data, sample size, intervals, distribution shift, and relevant baselines. An increase in self-reported confidence is not evidence of better calibration.
6. ADVERSARIAL: test invalid input, model disagreement, strategic gaming, false provenance, fabricated witness, prompt/data contamination and incomplete causal histories.
7. HISTORY: original model digest, retained highwater and original accepted checkpoint must exactly match durable storage.
8. ADMISSION: atomic one-use challenge consumption, accepted successor pointer and append-only receipt occur together, with crash-safe rollback to K_n on failure.
9. EXTERNAL: Git source readback, deployed exact Pages SHA, independent custody, and executable tests remain distinct claims.

## Decision semantics
ACCEPT only if every mandatory gate passes and authorized durable commit completes. REJECT definite violations such as evaluator modification or forged source records. HOLD missing independent evidence, inconclusive significance, ambiguous provenance, conflicting qualified witnesses, or inaccessible highwater. A rejected proposal may append a denial record but must not change accepted K_n.

## Multi-cycle safeguards
- Preserve test-set lineage and require fresh independent audit samples for later cycles to reduce adaptive overfitting.
- Track canonical state digests to detect no-ops, loops and repeated candidates.
- Predefine resource ceilings and stop conditions for stagnation and degraded reliability.
- Store evaluation artifacts and code versions so an independent reviewer can reproduce results.
- Never let a candidate revise its own acceptance threshold in the same transaction it seeks to pass.

## Prospective tests (NOT EXECUTED)
1. Toy probability model with genuinely improved held-out Brier score admits under fixed policy.
2. Better training score but worse held-out calibration rejects.
3. Candidate reads or modifies hidden evaluation data rejects.
4. Replayed evidence and cloned witnesses do not count as independent validation.
5. Missing evidence, insufficient sample size or uncertainty crossing threshold holds.
6. Mutation of policy/evaluator/authority by candidate self-approval rejects.
7. Crash injection at every durable transaction step preserves original accepted checkpoint and nonce consumption.
8. Cycles, no-ops, regressions and unbounded optimization fail closed.
9. Identity and original history remain unchanged after all decisions.

## Publication chain
SELF-BOUND-022 deployment failed after the GitHub Pages deployment remained syncing and timed out. SELF-BOUND-023 Pages run 49165788390 subsequently completed successfully for commit c4525c19b981752c2f15433478d42cafac274ec9. This does not retroactively convert the failed earlier deployment into success. The current SELF-BOUND-024 commit requires its own exact-revision deployment verification.

## Next
SELF 026 — The Distributed Mind: independent learners, model lineage, diverse evidence, quorum-bound collaboration, and anti-correlation tests without self-authorized global control.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
MODEL REVISION: BOUNDED AND TESTED BEFORE ADMISSION
EXECUTABLE QUALIFICATION: HOLD
EXTERNAL FINALITY: HOLD
