# SELF-BOUND-012 — The Custodial Self: Authenticated Authority Succession and Competing Checkpoints

Series: SELF 013 — The Custodial Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION — executable qualification and independent custody finality HOLD

## What custody means
A custodian is an enrolled authority permitted to propose or sign checkpoint succession under a defined authorization policy. Custody does not transfer or mutate the immutable identity_id. A signature alone proves possession of a signing key for the bytes signed, not authorization, independent witnessing, storage durability, or truth.

Roles:
- i: an originating identity with accepted state and immutable identifier;
- sid: challenge and custody admission logic;
- id: verification/reflection logic and separately sourced witness checks;
- K_n: authorized signer public key with validity interval and role;
- C_n: signed checkpoint binding state digest, history tip and predecessor;
- W_j: witness receipt from a separately controlled trust domain.

Role names are logical functions, not independent actors by themselves.

## Checkpoint content and binding
Canonical signed payload must contain domain separation, protocol version, identity_id, genesis digest, parent checkpoint digest, ordinal, retained highwater, accepted state digest, full history/receipt tip, frame and evaluation-suite versions, one-use challenge identifier, issuer key ID, authority epoch, and required independent witness policy. Sign the canonical bytes including all fields. Reject unknown critical fields or ambiguous encoding.

## Authority succession
For proposed custodian K_(n+1):
1. Authenticate original key enrollment from retained signed genesis and successor lineage.
2. Require current authority K_n to sign a one-use, domain-separated succession challenge identifying K_(n+1), the exact predecessor C_n, highwater, intended authority permissions, and start/end epochs.
3. Require K_(n+1) to prove possession with a distinct signed acceptance of those same binding fields.
4. Record challenge consumption, authority update, successor checkpoint pointer, and history receipt in a crash-safe atomic transaction before reporting success.
5. Reject replay, rollback, altered signer, incomplete authority overlap, out-of-epoch signatures, conflicting successor enrollments, and authorization by a key that has already been revoked or superseded.
6. A missing K_n cannot be bypassed by a self-declared successor; require a separately specified and preauthorized recovery quorum policy, or HOLD.

## Independent witnesses
Count distinct authority/trust domains, not duplicate read requests, mirrors, or derived reflections. Each witness signs an independently fetched digest and the claimed chain tip and highwater, along with an issuance time/epoch and domain ID. A valid signature from a witness is not evidence that the witness obtained data independently unless the acquisition mechanism and controls are verified.

## Competing checkpoint policy
When C_(n+1)^a and C_(n+1)^b claim the same predecessor and ordinal:
- preserve both as evidence, including incompatible signatures and source records;
- do not automatically select largest ordinal, freshest timestamp or majority of dependent mirrors;
- evaluate authorization, challenge uniqueness and durable highwater;
- if both appear authorized or evidence conflicts, HOLD without advancing accepted state until a preauthorized conflict-resolution procedure qualifies the successor;
- never silently rewrite the retained ancestor chain.

## Admission and failure semantics
ISSUE → VERIFY → CONSUME → ANCHOR → WITNESS.
A successor becomes ADMITTED only after all mandatory source authenticity, ancestry, authorization, replay, durability and witness predicates pass. If hosted publication or independent external finality is required, keep those as separate held gates. On any error, retain the prior qualified checkpoint unchanged and append an audit receipt through a separate, qualified failure-log path.

## Prospective qualification tests — not executed
1. Valid old-issuer/new-issuer cross-signatures and atomic authority transition.
2. Unauthorized new key, substituted key, revoked key, expired key, incorrect epoch.
3. Stale predecessor pin, replayed challenge, divergent highwater, altered parent signature.
4. Competing successors from same parent; no silent winner.
5. Duplicate witness in a different wrapper and same-origin mirror; deny false quorum.
6. Interrupted commit at every boundary; recovery retains accepted predecessor and one-use consumption.
7. Truncated historical receipts, modified original anchor, missing key enrollment; fail closed.
8. External immutable Git source and Pages exact-SHA readbacks verified independently.

## Next
SELF 014 — The Federated Self: multiple custodians, explicit quorum, partition resilience and accountable recovery.

IDENTITY: UNCHANGED
HISTORY: RETAINED
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
