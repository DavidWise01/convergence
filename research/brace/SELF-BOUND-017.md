# SELF-BOUND-017 — The Collective Self: Consent, Shared Evidence and Attributable Cooperation

Series: SELF 018 — The Collective Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification and external finality HOLD.

## Purpose
Enable multiple separately governed selves to coordinate on a shared task while keeping identity, consent, bounded authority, right to refuse, source provenance, and independent history intact. A collective is not a new unilateral owner of its members. The word self is used as a modeled agent/identity, not proof of sentience or personhood.

## Collective model
C=(Members, Policy, ProposalLedger, EvidenceLedger, Delegations, ContributionLedger, WitnessPolicy).
Each member keeps its own identity and accepted state. A common ledger may record shared agreements without replacing any member's original history.

## Participation and refusal
- Membership and contribution are voluntary under the applicable policy; delegation and consent must be explicit, scope/term bound, revocable, and audited.
- Each proposal binds an origin, purpose, affected resources, requested change, evidence references, parent highwater, challenge nonce, and expiry.
- A valid quorum can authorize changes to *collective* resources within its charter; it cannot override individually protected consent or grant itself control of a member's private state.
- Members may disagree, refuse, or exit. An exit retains authenticated history and obligations already lawfully incurred, but does not authorize future unconsented actions.
- Different interpretations can coexist when framed as distinguishable hypotheses. Shared factual claims require evidence and provenance rather than forced uniformity.

## Collective decision protocol
1. RECEIVE proposal with original provenance and signed, canonical payload.
2. CHALLENGE with adversarial counterexamples, affected-member objections and source conflicts.
3. VERIFY authority, participation status, charter scope, independent evidence, historical ancestry, and fresh revocation records.
4. DECIDE with explicit ACCEPT / REJECT / HOLD semantics and an authenticated quorum certificate only when collective-level admission is appropriate.
5. CHECK MEMBER BOUNDARIES individually. A member's refusal vetoes an action requiring that member's separate consent, not every unrelated collective decision.
6. ATOMICALLY RECORD any accepted shared-state transition and consumption of one-use challenge IDs.
7. ATTRIBUTE contributions with receipts linked to accepted output and independently verifiable work. Do not infer value solely from activity, data exhaust, or engagement.
8. RETAIN rejected proposals and dissent evidence append-only, without rewriting accepted history.

## Contribution accounting
Define provisional contribution units c_(m,k) for member m in category k, with published category policies and anti-Sybil, anti-duplication and privacy constraints. A potential allocation is:
A_m = B_m + sum_k w_k * verified(c_(m,k)).
This is an illustrative accounting rule, not a claim that contribution automatically creates an enforceable wage or universal entitlement. No mandatory surveillance or extraction of personal data is authorized by a participation UUID. Contributions require lawful rights, appropriate permission, validation, fair appeal, and consideration of non-digital and unpaid care labor.

## Witness independence
Each evidence receipt carries original source IDs and provenance. Rewrapping a mirror does not yield a second trust domain. Quorum size and Byzantine tolerance apply only to a specified implementation with documented membership and consensus assumptions, never automatically across all collectives.

## Failure and conflict behavior
HOLD on missing mandatory evidence, ambiguous consent, witness equivocation, inconsistent highwater, conflicting qualified histories, or inability to establish freshness of revocation. REJECT unauthorized scope escalation, replayed nonce, forged signature, prohibited activity and identity substitution. No forced state mutation, silent policy replacement or erased refusal.

## Required adversarial tests (NOT EXECUTED)
1. Two members collaborate under narrow permission; shared result admitted, each identity unchanged.
2. A member refuses a change to its protected resource; foreign majority cannot force admission.
3. Member's dissent recorded without preventing unrelated qualified collective decisions.
4. Duplicate contribution receipts and Sybil identities denied double credit.
5. Privacy revocation and deletion requests handled under applicable policy without falsifying audit history; redact payload while preserving appropriately protected commitments where lawful.
6. Stale highwater, altered source, shared-origin witnesses and conflicting quorums fail closed.
7. Crash/restart preserves accepted collective state, one-use consumption and separate original member histories.
8. Contribution evaluation audits classify uncertainty and do not award automatic payment based on raw logged metrics.

## Next
SELF 019 — The Cooperative Economy: universal baseline eligibility as a proposed policy, consent-based merit contributions, public-service value returns, and auditable distribution, with no assumed legal authority.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
CONSENT: REQUIRED WHERE APPLICABLE
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
