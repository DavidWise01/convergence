# BRACE v49 — Independent Custody Admission / Cold-Recovery Gate

Status: SPECIFICATION ONLY · predecessor v48 CI not yet qualified · EXTERNAL FINALITY HOLD.

## Boundary
BRACE v48 accepts two independently pinned HTTPS originals with distinct Ed25519
signing keys and exact read-only v47 registry highwater. Distinct hosts and keys
do **not** prove separation of operators, physical custody, or cold-restart survival.

BRACE v49 MUST NOT report independent custody PASS until a separately retained,
cryptographically bound evidence manifest passes all checks below, against a
trusted caller-held v48 registry tip. A report from the same publisher is not
an independent custody witness.

## Required evidence manifest (not enrolled)
- `domain`: `BRACE/INDEPENDENT-CUSTODY/v49`.
- `registryTip`, `recordCount`, `previousTip`: byte-for-byte match the
  caller-held v48 highwater; never fetch the sole authoritative pin from a
  candidate witness being evaluated.
- `subjectCommit`: exact immutable Git commit SHA and `v48ReportSha256`.
- `custodians`: two distinct, externally identified administrators, with
  separately established authority and disjoint signing-key control;
  hostnames and issuer aliases alone are insufficient.
- `retentionReceipts`: one for each custodian, recording evidence digest,
  immutable storage identifier, custody start time, retention commitment,
  issuer signature, and independently retained checkpoint predecessor.
- `coldRecovery`: a fresh verifier-issued challenge, documented offline
  isolation interval, power-off event, subsequent restore using an
  independently retained copy, process/device identification, exact recovered
  SHA-256, uninterrupted monotonic highwater and witness-signed observation.
- `challengeConsumption`: durable, one-use, atomic storage of the fresh
  challenge at each independent custodian; replay, rollback and concurrent
  duplicate claims must fail across restarts.
- `witnessAttestations`: separate witness identities, public-key roots
  pinned before the ceremony, authenticated signed statements referring to
  the same recovery challenge and exact evidence digests.
- `evidenceLocations`: externally retrievable immutable bytes whose
  double-read SHA-256 matches the manifest. A GitHub Actions artifact alone
  is insufficient evidence of independent custody.

## Fail-closed admission
1. Recover and validate v47 consumed-challenge registry against caller-held tip.
2. Complete v48's two independently pinned original/signature verifications.
3. Verify v43–v48 complete CI matrix and publication readback results.
4. Check independently established custodian authority and unique key control.
5. Verify retention receipts, precursor chain, cold-restart observation,
   externally retained immutable bytes and fresh one-use consumption.
6. Reject missing sources, noncanonical records, changed prefixes, clock-only
   ordering claims, duplicate administrators, stale keys, replay, wrong SHA,
   mismatched highwater and any evidence requiring circular trust.
7. Only then qualify **independent custody admission**. Physical cold recovery
   and external finality require their own positive witnessed results;
   do not infer either from a passing source-level verifier.

## Observed during creation (2026-12-12)
The v47 run 49014814715 and v48 run 49015143543 were queued on inspection.
The v48 Pages deployment 49015201872 was queued on inspection. These are
observations, not permanent assertions. No independent administrators or
physical recovery receipts were supplied or enrolled.

**Current qualification:** v49 specification COMMITTED (if Git commit
confirmed); v49 implementation NOT QUALIFIED; custody UNVERIFIED;
cold recovery UNVERIFIED; external finality HOLD.

Hegemonic. Diodic. Temporal.
