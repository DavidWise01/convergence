# BRACE v78 — Signed Pre/Post Boot Recovery Transcript and Highwater Screen

## Verified predecessor
The v77 GitHub Actions qualification [49128439279](https://github.com/DavidWise01/convergence/actions/runs/49128439279) and corresponding latest Pages run [49128446741](https://github.com/DavidWise01/convergence/actions/runs/49128446741) completed SUCCESS. The provisional v74 GitHub-only checkpoint SHA-256 remains `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`.

## Evidence model
`brace_cold_recovery_v78.mjs` screens two distinct Ed25519-signed records, one before an asserted shutdown and one after an asserted restart. It binds the same witness, original checkpoint and retained byte hash; insists upon different boot IDs and one-use challenge IDs; checks signed pre-boot linkage, chronological ordering and freshness, and rejects a substituted, rolled-back or incomplete highwater record.

The witness public key must match a pinned SPKI SHA-256 fingerprint. However, the input trust-anchor provenance remains explicitly `NOT_ESTABLISHED`; synthetic signatures and caller-supplied boot labels do not establish that either boot actually occurred, that power was lost, that a separate machine held the checkpoint, or that the same hardware restarted. A signed transcript is not proof of physical interruption.

## Real-world intake policy
The production `brace_cold_recovery_inventory_v78.mjs` reads the existing v75 external evidence inventory. All external trust, witness, recovery, and durable-retention fields are still null. A valid result therefore says `COLD_RECOVERY_EXTERNAL_EVIDENCE_ABSENT_ADMISSION_HOLD`, `verifiedColdBoot:false`, `independentExternalCustodian:false` and `externalFinality:HOLD`. Any externally claimed evidence inserted without independently verified intake causes a stop, not promotion.

## Adversarial tests
Fifteen synthetic fixture tests challenge incorrect Ed25519 trust fingerprints, altered signatures, duplicate boot IDs, reused challenge IDs, substituted recovered bytes, changed source checkpoint, stale signed predecessor links, highwater rollback, future clock values, and invented physical recovery. These validate the screening logic only.

## Hosted qualification — December 13, 2026

[BRACE v78 GitHub Actions run 49128727340](https://github.com/DavidWise01/convergence/actions/runs/49128727340) completed **SUCCESS**. The Node 22 and Node 24 test jobs and a separate commit-pinned GitHub HTTPS source/report double-read job all passed. Node 22 logged **15 tests, 15 passed, 0 failed**.

The real source inventory returned `COLD_RECOVERY_EXTERNAL_EVIDENCE_ABSENT_ADMISSION_HOLD` with `verifiedColdBoot:false`, `independentExternalCustodian:false`, and `externalFinality:HOLD`; all seven independent evidence fields remain absent.

The tests used synthetic keys and synthetic boot records. **This is software screening qualification only. It neither demonstrates actual power interruption nor establishes independent off-host custody.**

## Admission and finality
A physical recovery qualification needs externally witnessed power interruption, independent operator/key verification, a separately retained and authenticated original checkpoint, a fresh one-use challenge, and evidence of durable consumption and post-restart readback under independent administrative control. None of those real-world conditions has been established.

**Independent custody: UNVERIFIED. Physical cold recovery: UNVERIFIED. External finality: HOLD.**

**Hegemonic. Diodic. Temporal.**
