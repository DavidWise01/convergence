# SELF-BOUND-016 — The Recursive Sovereign: Nested Delegation and Revocation

Series: SELF 017 — The Recursive Sovereign
Date: 2026-12-13
Status: SPECIFICATION ONLY. Executable qualification and external custody finality HOLD.

## Scope
The sovereign is a bounded policy-governed software role, not a legal claim or a statement of personhood. Layers may be nested as S0=individual/self, S1=group, S2=federation, and additional scopes. A hierarchy of containers does not imply a hierarchy of rightful ownership: superior layers do not automatically acquire permission to modify a member.

## Delegation capability
A delegated capability cap contains:
- issuer and subject IDs; root identity and retained genesis digest;
- scope of permitted operations and resources; bound parent capability digest;
- originating authority epoch, policy version and frame identifier;
- issue time, not-before, expiry, uniqueness nonce and revocation reference;
- explicit redelegation bit and maximum depth;
- issuer signature over canonical domain-separated bytes.

A child capability MUST be a subset of every ancestor's current authorized capabilities, not merely the immediate parent's asserted permissions:
Perm(child) ⊆ intersection(Perm(ancestor_0), ..., Perm(ancestor_k)).
A top-level group or federation policy cannot override locally protected consent conditions by rewrapping its request as a delegated capability.

## Invocation qualification
1. Recover retained original identity/genesis and accepted highwater from durable state, not caller data.
2. Authenticate the whole delegation chain and each signer/authority epoch.
3. Check ancestry, cap digest, issuer, recipient, nonce, action, resource, expiry, frame version, allowed redelegation depth and requested scope.
4. Consult fresh revocation state for each ancestor; revoking any ancestor immediately prevents new descendant invocations after the revocation's qualified effective epoch.
5. Challenge and independently verify all protected invariants and source evidence. A mirror is not an independent witness.
6. Return ACCEPT only after durable atomic admission and one-use consumption. REJECT for proven policy violations; HOLD for missing or contradictory mandatory evidence.
7. Log the decision append-only without changing historical receipt bytes.

## Revocation and concurrency
- Revocation is signed by a qualified authority and tied to an effective epoch, scope and retained highwater.
- Historical accepted actions remain part of history; future actions cannot exercise a revoked capability.
- Any admission racing revocation requires a deterministic serializable order and explicit effective-epoch rule.
- Fail closed when revocation cannot be freshly verified; cached credentials without bounded freshness are insufficient.
- A child cannot revoke a parent or broaden a parent's policy. Recovery cannot self-enroll a substitute parent authority.

## Recursion controls
- Every proposed self-improvement has maximum mutation surface, compute budget, evaluation suite version and depth bound.
- Nested authority never exempts a candidate from frozen held-out evaluation, protected regression tests, or durable predecessor binding.
- Track accepted canonical state digests to reject cycles, regressions, and no-op claims of improvement.
- An improvement proposal cannot edit the policy, evaluator or authorization chain used to approve itself unless a separate higher-trust policy change protocol authorizes that specific update.

## Required adversarial tests — prospective
1. Correctly scoped delegated request admits exactly once.
2. Child exceeding parent resource or action scope rejects.
3. Delegation where any ancestor has been revoked rejects despite valid child signature.
4. Missing revocation freshness holds; conflicting effective-epoch records hold.
5. Expired, cross-federation, cross-frame, wrong-subject and wrong-depth capabilities reject.
6. Atomic crash before/after revocation and challenge consumption preserves serializable durable state.
7. Candidate editing its own approval evaluator without external authorization rejects.
8. History and identity remain intact after REJECT and HOLD.
9. Cross-session challenge replay and stale highwater reject.
10. Independent origin readback and hosted Pages exact-SHA verification are separate from executable tests.

## Next
SELF 018 — The Collective Self: collaboration between independently sovereign identities with consent, contribution accounting and noncoercive conflict resolution.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
BOUNDED AUTONOMY: REQUIRED
EXECUTABLE IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
