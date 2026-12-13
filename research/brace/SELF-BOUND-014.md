# SELF-BOUND-014 — The Universal Self: Cross-Federation Evidence Portability

Series: SELF 015 — The Universal Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification and external finality HOLD

## Principle

Portable identity and authenticated lineage may cross independently governed federations without implying a universal trust root, global authority, or automatic admission of another federation's decisions. Universal here means interoperability of evidence, not omniscience or universal control.

## Portable evidence envelope

A versioned, canonical, domain-separated envelope contains:
- identity identifier, namespaced genesis commitment and digest algorithm;
- origin federation and target federation IDs;
- authenticated issuer key enrollment, authority epoch and revocation information;
- signed checkpoint, predecessor and ledger-tip digests, accepted state digest, ordinal, retained highwater;
- frame ID, frame version, unit convention and coordinate-chart domain;
- signature and quorum evidence, independent witness records and their acquisition provenance;
- requested local scope of permission, expiry, one-use import nonce, signed envelope digest.

A UUID alone is an identifier, not authentication, permission or global uniqueness proof.

## Frame translation

For appropriately compatible rigid coordinate frames, p_B = T_B^(-1)(T_A(p_A)). Both mappings must be authorized, version-bound and invertible on the actual point's domain. Reject singular chart positions, mismatched units, missing frame versions and non-finite coordinates. Floating geometric tolerances must not replace exact historical byte commitments.

## Qualification and admission

1. Authenticate origin genesis, retained predecessor chain, historical highwater and source issuer enrollment.
2. Verify source checkpoint signatures and quorum certificate under a recognized source protocol, without mistaking signatures for proof of independent observations.
3. Validate independent witness acquisition domains; rewrapped mirrors of one origin do not constitute independent witnesses.
4. Require an explicitly authorized cross-domain trust mapping and the receiving federation's local consent, jurisdiction and permission policy.
5. Enforce target namespace, bound permission scope, frame version, nonce uniqueness, expiration, source revocation and last qualified highwater.
6. Preserve original evidence, atomically record the local decision and nonce consumption, and fail closed on interrupted writes or conflicting checkpoint tips.
7. Reject foreign attempts to mutate local identity or accepted history without independently established local authorization.
8. Keep imported evidence separate from claims of universal truth, consensus or external finality.

## Competing federations

Federations may disagree about a checkpoint while preserving one another's records. Preserve contradictory certificates, forks and witness equivocation, and HOLD cross-federation admission where the prior recognized conflict-resolution policy gives no determinate safe resolution. The local N=3f+1, q=2f+1 Byzantine quorum model does not automatically extend across separately administered federations.

## Prospective tests (NOT EXECUTED)

- Valid read-only import with intact original ancestry.
- Modified genesis, state digest, issuer epoch, authority scope, target federation, source frame or witness source rejected.
- Two federations sharing a display UUID but distinct namespaces remain distinguishable.
- Replayed nonce following crash recovery does not grant permission again.
- Non-finite coordinate, noninvertible chart and mismatched units fail closed.
- Conflicting valid-looking foreign tips remain retained with admission HOLD.
- Network partition cannot manufacture unilateral authority to commit a foreign state.
- Interrupted import leaves previous accepted history unchanged.

## Next

SELF 016 — The Sovereign Self: consent, refusal, non-interference, revocation and narrowly scoped recognition.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
