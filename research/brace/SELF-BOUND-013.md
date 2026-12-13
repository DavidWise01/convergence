# SELF-BOUND-013 — The Federated Self: Quorum and Partition Recovery

Series: SELF 014 — The Federated Self
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; NO EXECUTABLE QUALIFICATION CLAIMED

## Purpose
Extend SELF-BOUND-012 authenticated custody into a federation of independently governed custodian domains. Identity remains immutable; the qualified historical lineage is append-only. Different mirrors of one source do not become independent custodians.

## Membership and checkpoint
Canonical signed committee epoch includes identity, genesis digest, current members, each member's enrolled public key and authority epoch, quorum policy, preceding committee epoch, and retained highwater. Canonical successor checkpoint binds predecessor digest, state digest, ledger tip, ordinal, committee epoch, one-use challenge, signer authority and evidence provenance. Authenticate retained original ancestry; never trust a caller-supplied tip.

## Quorum model
In a standard authenticated Byzantine fault model, N=3f+1 custodians can tolerate at most f Byzantine faults with commit quorums q=2f+1, provided a correct consensus protocol also enforces non-equivocation through locks, rounds and view changes. Two quorums intersect in at least f+1 members, including at least one honest member under the stated fault bound. Counting signatures alone is not a consensus implementation.

## Admission
1. Recover and verify signed genesis, predecessor, committee epoch, accepted highwater and original retained ledger.
2. Reject unknown/expired/superseded keys, source laundering, duplicate domains, inconsistent epoch, stale predecessor or consumed challenge.
3. Require a valid quorum certificate under a specified conflict-safe consensus protocol. Bind all signatures to exactly the same checkpoint bytes, parent, ordinal, epoch and challenge.
4. Atomically install new accepted state, highwater, history receipt and challenge consumption; a partially persisted transition is not admitted.
5. Obtain any separately required external source and independent witness readbacks before claiming external finality.
6. On invalid or inconclusive evidence, HOLD without modifying the last qualified accepted state; preserve denial receipts through qualified append-only logging.

## Partition and conflict
A partition without quorum cannot accept a new checkpoint, although it may retain clearly marked unadmitted observations. On reconnection, collect original signed branch evidence; verify complete ancestry and quorum certificates. If two conflicting apparently valid certificates exist for the same parent and ordinal, preserve both, record equivocation and HOLD rather than select the newest timestamp or largest ordinal. Membership changes require a formally safe joint/transition protocol to prevent split authority.

## Required tests (prospective, not executed)
- Seven-node committee with f=2 requires five distinct authorized votes, not merely four available nodes.
- Duplicate identities across different wrappers do not increase quorum.
- Stale predecessor, fork, altered state bytes, expired issuer and forged witness fail closed.
- Interrupted atomic commit and cross-session replay preserve last qualified state and one-use consumption.
- Both branches of conflicting qualified certificates are retained, never silently overwritten.
- Membership epoch changes retain quorum safety across partitions.
- Exact source readback, CI tests, Pages deploy and hosted independent finality remain separate gates.

## Next
SELF 015 — The Universal Self: portable multi-frame provenance across federations with explicit jurisdiction and conflict policy.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
