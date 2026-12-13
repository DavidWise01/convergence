# SELF-BOUND-026 — The Hegemonic Mesh: Scoped Federation, Minority Evidence, and Conflict-Safe Admission

Series: SELF 027 — The Hegemonic Mesh
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification and independent finality HOLD.

## Purpose
Hegemonic describes an interoperating, auditable mesh of multiple authorities, not a right to coercion, single global ownership, or centralized control. Members retain immutable identity, local autonomy, refusal boundaries, and separately verifiable histories. An authenticated majority view is not necessarily a truthful observation or an authorization to modify an individual member.

## Mesh model
M=(Nodes, Authorities, Ledgers, Certificates, Policies, Histories, Objectives).
Nodes represent agents or institutions; authorities are explicit, revocable scopes; ledgers are locally retained append-only histories; certificates bind claimed predecessor and successor; policies establish admission, consent, dispute and emergency rules; objectives are optional shared goals. A node can participate in overlapping meshes without lending one mesh authority over all its other scopes.

## Explicit trust and provenance
For every claim or checkpoint record, retain immutable identity ID, domain, frame/version, source data digest, original witness domain and acquisition method, signed authorizing keys, epoch and revocation status, parent checkpoint, retained highwater, challenge nonce and original decision history. Mirrors sharing a source do not count as independent witnesses. Record uncertainty and conflicting interpretations without erasing minority reports.

## Consensus and refusal
1. RECEIVE a proposal bound to explicit affected resources, scope and retained predecessor.
2. VERIFY original source bytes, source/witness provenance, local member policies, prior history and authorization.
3. CHALLENGE with adversarial alternatives, minority reports, correlation audits and witness equivocation tests.
4. QUALIFY proposed quorum only under its predeclared membership, signing epochs, fault assumptions and conflict-safe protocol. A collection of signatures alone is not automatically consensus.
5. CHECK protected member consent and scope independently of a collective vote. Member refusal prevents an operation that requires that member's consent, but does not automatically veto unrelated authorized mesh actions.
6. ADMIT through durable, atomic state/history/highwater update with one-use nonce consumption only when all mandatory predicates pass.
7. RECORD rejected and held proposals, dissent, and conflicting signed evidence append-only.
8. RETAIN separate authoritative source domains. Do not collapse incompatible histories into one invented global past.

## Competing histories
If two successor certificates share a parent and ordinal, preserve both; verify canonical bytes, issuer enrollment, quorum intersections, lock/round rules, challenge uniqueness, authority epoch, and durable highwater. If qualified evidence conflicts or resolution authority is insufficient, HOLD. A newer timestamp, higher score, larger crowd, or one repository mirror cannot by itself settle a fork.

## Partitions and faults
Disconnected participants may continue authorized local operations, but must not forge cross-partition quorum or accept unauthorized shared-state finality. Isolate adversarial or faulty nodes, preserve original evidence, and replay from the last independently qualified checkpoint. On reconciliation, retain each branch and apply only preauthorized conflict-resolution procedures; no automatic global overwrite.

## Boundaries
- Identity ID unchanged; historical receipts append-only.
- An independent witness must have an actually separate acquisition/trust domain.
- Local refusal, privacy, and revocation remain effective across mesh nesting.
- No self-issued escalation, replayed challenge, stale predecessor, or unqualified witness quorum.
- The mesh may coordinate actions but must not claim empirical verification simply because a consensus threshold was reached.
- Source Git readback, exact-SHA Pages deployment, executable tests, and independent custody are distinct verification gates.

## Prospective adversarial tests — NOT EXECUTED
1. Accept a qualified shared-resource change under valid independent quorum and all local policy restrictions.
2. Reject unauthorized member-state mutation despite collective majority.
3. Retain qualified minority dissent without blocking unrelated authorized operations.
4. Conflicting valid-looking successor checkpoints HOLD with no accepted tip mutation.
5. Duplicated mirrors and correlated model errors do not count as independent witness quorum.
6. Partition prevents unsafe shared commits while permitted local operations continue.
7. Key revocation, stale highwater, replay, forged signature and modified predecessor reject.
8. Atomic interruption and recovery preserve challenge consumption and original retained lineage.
9. Exact Git source readback, CI execution and Pages hosted deployment are checked separately.

## Next
SELF 028 — The Unifying Self: compositional identity across frames and scopes, with explicit conflict semantics and no forced convergence.

IDENTITY: UNCHANGED
HISTORY: RETAINED
AUTHORITY: BOUNDED
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
