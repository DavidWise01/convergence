# SELF-BOUND-023 — The Epistemic Self: Evidence, Inference, and Calibrated Uncertainty

Series: SELF 024 — The Epistemic Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY. EXECUTABLE QUALIFICATION AND EXTERNAL FINALITY HOLD.

## Purpose
Distinguish observation, inference, speculation, contradiction, and insufficient evidence. The term self denotes a modeled identity/agent function, not a consciousness claim.

## Claim record
Every claim binds stable ID, exact proposition bytes/digest, originating evidence and witness provenance, model/version, observer frame, causal parents, evidence time, prior/posterior where justified, uncertainty, and append-only signed decision receipt. A probability expresses support conditional on stated premises, not absolute truth.

## Evidence classification
- OBSERVED: an authenticated original measurement with uncertainty and method; authenticity does not prove factual correctness.
- INFERRED: proposition conditional on a stated statistical/causal model and verified evidence.
- SPECULATIVE: mathematical or explanatory proposal lacking adequate observations.
- UNKNOWN: insufficient information for a justified conclusion.
- CONTRADICTED: conflicts with a qualified invariant or properly evaluated evidence, subject to uncertainty.
Do not elevate mirrors, self-consistent theories, or unobserved cosmological predictions into observations.

## Bayesian revision
For P(E)>0, P(H|E)=P(E|H)P(H)/P(E). Keep priors, likelihood model, alternative hypotheses and evidence dependence explicit. Repeated observations that share the same source are not independent events. Nonfinite probabilities or incorrect normalization reject the update.

## Calibrated decisions
Set action thresholds and protected loss functions prior to evaluation. Assess calibration on independent held-out observations (e.g. Brier score and reliability bins). Higher self-reported confidence is not measurable improvement. Epistemic status (known/inferred/unknown) and action authorization (ACCEPT/REJECT/HOLD) are separate classifications.

## Protocol
1. RECEIVE source-authenticated claim and original historic tip.
2. CLASSIFY direct evidence, inference, speculation, and unresolved gaps.
3. CHALLENGE via alternative models, counterexamples, circular provenance, selection effects and leakage checks.
4. UPDATE beliefs under a documented probabilistic model or retain explicit intervals/unknown.
5. VALIDATE on frozen held-out data and truly independent evidence where mandated.
6. DECIDE: admit only qualified actions within authority, privacy, consent, resource and risk bounds; otherwise REJECT or HOLD.
7. RETAIN original evidence and revision receipt append-only, using separate qualified durable challenge consumption.
8. CORRECT by appending a superseding version with a link to the original, never overwriting past interpretations.

## Invariants
Identity unchanged, ledger append-only, exact original provenance intact. No hallucinated witness independence, no universal-time assumptions, no authority escalation by improved score, no unsupported certainty, no replacing historical byte commitments with numerical tolerance.

## Prospective tests (NOT EXECUTED)
1. Exact normalized toy Bayes update reproduces independent baseline.
2. Correlated duplicate evidence does not double count independent support.
3. Invalid priors, zero evidence normalization and nonfinite figures fail closed.
4. Circular citation cannot elevate speculation to observation.
5. Different explanatory models retain their assumptions and measured uncertainties.
6. Held-out calibration degradation defeats a self-improvement claim.
7. Crash/replay preserves prior receipts and one-use nonce consumption.
8. Source readback, CI, exact-SHA GitHub Pages and independent custody remain separate gates.

## Publication incident
The predecessor SELF-BOUND-022 Pages run 49155873104 built and uploaded its artifact successfully, but deploy-pages@v5 remained queued/syncing and timed out at 600000 ms. The deployment step FAILED and was canceled. The root cause of prolonged Pages syncing is not proven. Preserve this failure and hold exact hosted publication; a new commit does not repair the preceding deployment automatically.

## Next
SELF 025 — The Recursive Knower: bounded model revision, meta-learning, and calibration preservation.

IDENTITY: UNCHANGED
HISTORY: RETAINED
UNCERTAINTY: EXPLICIT
EXECUTABLE IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
