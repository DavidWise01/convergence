# CONVERGENCE-069 — Independent Witness Checkpoint Succession

## Purpose
Extend CONVERGENCE-068 signed issuer snapshots with separately governed original highwater attestation channels and durable, issuer-authenticated monotonic checkpoints that survive process restart.

## Trust boundary
The verifier requires caller-pinned witness identities, Ed25519 public-key fingerprints, original signed checkpoint bytes, SHA-256 digests, and retained predecessor tips. It never derives enrollment or finality from untrusted endpoints. Two URLs, keys, processes, or copies administered by the same authority do not prove independent custody.

## Canonical witness statement
Domain separator: CONVERGENCE-069/WITNESS-CHECKPOINT/v1.
Fields: witness identity; enrolled public-key fingerprint; exact retained CONVERGENCE-068 ledger tip; exact issuer A and B snapshot SHA-256 hashes; successor ordinal; unique nonce; previous checkpoint SHA-256; signed statement digest; informational issuance timestamp. Verify signature over canonical original bytes.

## Admission rules
1. Requalify original 067 and 068 evidence before accepting any 069 checkpoint.
2. Exact published-byte readback must match an out-of-band original SHA-256 pin; a second read of the same service is not another independent witness.
3. Each successor ordinal must equal predecessor ordinal plus one, with exact pinned previous checkpoint digest.
4. Each enrolled independent witness must sign the same authenticated source highwater, and evidence of distinct administrators must be separately established.
5. Reopen the durable journal after restart; reverify original signatures, predecessors, consumed nonces, and the caller-pinned highwater.
6. Replay, rollback, erasure, fork, signature substitution, key substitution, stale source tip, conflicting signed checkpoints, publication mismatch or missing original evidence fail closed.
7. One-use nonce consumption and highwater advancement must be atomic; modeled interruptions do not establish physical power-loss safety.
8. No autonomous new signing, self-modification, retries, deployment or finality promotion when qualification fails.

## Adversarial tests required
Valid two-witness succession; restart readback; same-admin twin endpoints; same-key alias; signature forgery; unknown or rotated key; stale 068 tip; separately signed competing forks; changed original bytes; missing/duplicate publications; nonce replay; journal truncation; erased checkpoint; replaced 067/068 original; cross-witness disagreement; simulated interruption; attempted promotion by locally administered witnesses.

## Qualification and evidence
Record independently retrievable original URLs, immutable source versions, full SHA-256 pins, verifier-visible public-key fingerprints, administrator-control evidence, ordinal and previous digest, durable retained tip, and cross-session readback. Local fixture PASS means synthetic qualification only; it is not independent custody.

Status: implementation NOT YET VERIFIED; independent custody UNVERIFIED; external finality HOLD; deployment HOLD.

## Implementation order
Implement canonical read-only verifier and caller trust-anchor manifest; durable monotonic checkpoint registry; adversarial fixtures; Python 3.12 and 3.13 CI; immutable original HTTPS report readback. Publish only supported evidence and preserve HOLD until genuine independent witness originals pass.