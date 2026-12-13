# SELF-BOUND-028 — The Living Archive: Durable Versioning and Provenance-Preserving Renewal

Series: SELF 029 — The Living Archive
Date: 2026-12-13
Status: DESIGN SPECIFICATION ONLY; executable qualification and external custody finality HOLD.

## Purpose
Create a durable archive in which immutable source identity, original observations, signed lineage, model interpretations and conflicting branches can all be reconstructed. The self may revise knowledge without retroactively changing the original records. A living archive is a versioned information system, not evidence that memories or identity are conscious.

## Archive model
L=(Identity, Records, Versions, History, Evidence, Knowledge, Invariants).
Identity is a namespaced immutable commitment tied to authenticated genesis and enrollment, never a UUID standing alone as proof. Each content-addressed record has canonical bytes, digest algorithm, source authority, capture context, time/frame metadata, evidence class, privacy/access policy, and provenance references. Every accepted version commits to its parent version(s), state artifact digest, original source receipts, decision/qualification evidence, signer epoch and retained highwater.

## Record classes
- ORIGINAL: direct source acquisition, with source and capture limitations retained.
- DERIVED: processing or transformation with explicit input digests and reproduction method.
- INTERPRETATION: conditional conclusion with model version and uncertainty.
- CORRECTION: new superseding record pointing to the original, not an overwrite.
- CONFLICT: separately retained incompatible claims or competing signed successors.
- DENIAL: rejected or held attempt with reason, authorization scope and evidence.
Never silently convert an interpretation or repeated copy into independent original evidence.

## Lineage and version rules
1. Retain immutable genesis commitment and signed original records under their authorized retention terms.
2. Version identifiers are derived from canonical payload digests, not bare wall-clock time.
3. A version may branch; merges create a new qualified node referencing every incorporated parent and preserving divergent evidence.
4. Verify the full required predecessor DAG, signature authority epochs, nonce uniqueness, source acquisition provenance and exact bytes.
5. Cross-domain imports create references to source records and verify interfaces/permissions; they cannot rewrite independent original histories.
6. Knowledge changes append a revision citing prior claim, evidence and evaluation policy.
7. Histories with conflicting finality certificates remain retained with admission HOLD unless an independently authorized reconciliation policy resolves them.
8. No numerical tolerance substitutes for exact archival bytes and digests.

## Custody, persistence and recovery
- Stage artifacts, validate content-address and signatures, and atomically commit accepted tip, immutable version receipt, history highwater, and one-use challenge consumption.
- Crash injection must not permit an accepted version whose content bytes or nonce state were not durably stored.
- Recover by reading durable retained highwater rather than trusting caller pins. Verify original genesis and every required predecessor before resuming.
- Missing retained source, tampered history, revoked key, conflicting qualified tips or incomplete recovery causes HOLD; no synthesized missing ancestors.
- Independent witness acquisition domains must be demonstrated, not inferred from number of mirrors.
- A Git commit and GitHub Pages success are publication observations, not independent custody or crash-safety proofs.

## Access, privacy and lawful retention
Append-only integrity does not justify indefinite storage or disclosure of personal data. Attach explicit retention periods, authorization, encryption, disclosure scope, and legally applicable deletion/correction mechanisms. When a record must be erased, record an appropriately protected tombstone or non-sensitive audit commitment where lawful, and do not continue exposing deleted payload bytes through public mirrors. A lawful deletion requirement may limit absolute byte-for-byte future reconstructability; document the resulting boundary rather than asserting both full deletion and full recovery.

## Query and provenance
Q(identity, version/time, allowed scope, evidence class) returns authorized matching record references and linked source lineage, as well as revision, branch and conflict markers. Queries must not expose evidence outside granted scope. A query result should distinguish OBSERVED, INFERRED, SPECULATIVE, UNKNOWN and REVOKED access status.

## Adversarial tests required (NOT EXECUTED)
1. Genesis → signed version succession round-trip with byte-exact verification.
2. Parallel branches preserve both ancestors and divergent interpretations.
3. Merge cannot erase a parent or silently select a competing tip.
4. Altered record, signer, authority epoch, source digest or predecessor fails closed.
5. Duplicate challenge, replay and stale highwater rejected across crash recovery.
6. Independent source provenance distinguished from repeated mirrors.
7. Revocation of read permission blocks subsequent queries without falsifying historical decision receipts.
8. Authorized deletion/redaction does not leave forbidden personal data accessible through archive queries.
9. Resource-limit exhaustion retains qualified state and returns HOLD rather than partial acceptance.
10. Git exact readback, CI execution, Pages exact-commit deployment, and independent custody are evaluated separately.

## Publication predecessor
SELF-BOUND-027 source commit d605243887b4e9a7c5b0a828d51220e976db2630 had GitHub Pages workflow 49172005330 completed with conclusion success. That run is distinct from hosted content verification and this new exact-revision deployment.

## Next
SELF 030 — The Regenerative Self: renewing models and infrastructure within bounded resource, energy, and institutional budgets while preserving archival integrity.

IDENTITY: UNCHANGED
HISTORY: APPEND ONLY (SUBJECT TO LEGALLY MANDATED PRIVACY/RETENTION CONTROLS)
VERSIONS: DISTINCT AND PROVENANCE-LINKED
IMPLEMENTATION: HOLD
EXTERNAL FINALITY: HOLD
