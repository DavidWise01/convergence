# SELF-BOUND-015 — The Sovereign Self: Refusal, Consent, and Non-Interference

Series: SELF 016 — The Sovereign Self
Date: 2026-12-13
Status: SPECIFICATION ONLY; executable qualification and independent custody finality HOLD.

## Scope and interpretation
The term sovereign describes a bounded software authority model, not legal state sovereignty, personhood, unrestricted autonomy, or a claim of consciousness. Each actor may read and independently evaluate evidence within its permitted scope. No foreign federation may rewrite local state merely by supplying a valid signature or quorum from a different domain.

## Decision operator
Inputs: identity ID, accepted state digest and highwater, request digest, requester ID and credential, declared action and scope, authorization proof, consent policy and consent receipt where required, frame/version identifiers, challenge ID, source evidence, timestamps/epochs and resource budget.

The outcome is one of:
- ACCEPT: mandatory verification succeeds, requester is authorized, scope is permitted, consent is valid if required, all hard invariants pass, and durable admission succeeds.
- REJECT (NO): a mandatory policy predicate fails, including no authority, expired permission, explicit refusal, invalid cryptography, prohibited scope, or invariant violation.
- HOLD: mandatory evidence or fresh revocation data is unavailable, or qualified histories conflict. HOLD never silently becomes ACCEPT.

No amount of self-declared trust, majority of dependent mirrors or score improvement overrides a local protected authorization rule.

## Consent
Consent is explicit, scope-bound, auditable, and time/epoch-bounded. Bind the consent receipt to identity, action, requester, purpose, scope, policy version, nonce and retained predecessor tip. Verify revocation status. A refusal is independently recordable as a terminal decision about the given request, not proof that every factual claim in the request was false.

Policies may authorize limited operations without individual user consent when a separate legitimate authority exists; no capability or moral right is inferred from a software model alone.

## Non-interference
1. Foreign READ or VERIFY is permitted only under the local sharing/privacy policy.
2. Foreign WRITE, DELETE, REKEY, SIGN, DELEGATE, or CHECKPOINT_ADMIT operations require explicit scoped authorization from the affected domain.
3. A remote quorum certificate is evidence about its own federation, not an automatic local grant.
4. Reject replayed challenge IDs, altered scope, stale caller pins, frame mismatches, missing original anchors, and unauthorized successor keys.
5. A denied or held request cannot mutate accepted state. A denial audit receipt must not replace prior history.
6. Persist refusal/approval with atomic one-use nonce consumption and retained highwater; fail closed after interrupted transactions.
7. A system cannot revise its policy to self-authorize a previously rejected change without separate policy-change authority.
8. Where requirements conflict, retain both authenticated records and HOLD until a preauthorized procedure resolves the conflict.

## Tests required (not executed)
- Properly scoped authorized request admits exactly once.
- Explicit refusal wins over a foreign federation majority.
- Duplicate nonce, replay, forged consent, modified scope, expired capability and revoked credential reject.
- Unavailable consent source and contradictory authenticated revocation records HOLD.
- Remote cross-federation READ cannot escalate to local WRITE or REKEY.
- Interrupted durable commit never both accepts and preserves unconsumed challenge.
- Policy-change self-escalation and witness-origin laundering reject.
- Identity, ancestor bytes and highwater remain unchanged after rejection and hold.

## Next
SELF 017 — The Recursive Sovereign: nested scopes, delegated capability revocation, cross-level non-interference and bounded self-improvement.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
EXECUTABLE IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
