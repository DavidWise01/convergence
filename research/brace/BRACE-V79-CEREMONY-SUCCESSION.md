# BRACE v79 — Candidate Cold-Recovery Ceremony and Local Succession

## Verified predecessor
BRACE v78 GitHub Actions run 49128769113 completed SUCCESS. The v78 GitHub Pages deployment 49128776929 completed SUCCESS for the final source and report. The provisional GitHub-only original checkpoint SHA-256 is `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`.

## Signed ceremony design
The `brace_ceremony_succession_v79.mjs` implementation verifies separately signed Ed25519 pre-shutdown and post-restart transcripts. It enforces distinct boot identifiers, a bound one-use challenge, matching checkpoint and exact retained checkpoint byte hashes, a signed predecessor digest, monotone observed times and valid challenge interval. A candidate ceremony must declare `powerLossIndependentlyWitnessed:false` and `externalFinality:HOLD`.

## Append-only local succession
A candidate receipt binds a ceremony ID, ordinal, prior receipt hash, challenge, checkpoint and signed transcript hashes. It rejects a missing predecessor for an ordinal greater than one, repeated identifiers, backward ordinal or broken hash linkage. Local receipt output uses exclusive creation, file fsync, directory fsync and byte-for-byte readback; duplicate writes are refused. This is **local filesystem one-use consumption**, not proof of independent off-host durability or physical power cycling.

Fifteen adversarial tests cover invalid witness fingerprints, false claimed physical recovery, switched retained bytes, challenge replacement, duplicate boot identifiers, invalid signatures, stale predecessor hashes, nonmonotone clocks, ordinal jumps, competing predecessor hashes, and local replay. These use synthetic keys and synthetic boot events exclusively.

## Production evidence
The read-only real evidence inventory contains no independently verified witness signature, outside retained checkpoint, durable external one-use consumption or independently witnessed physical power interruption. The production gate must return `BRACE_V79_EXTERNAL_CEREMONY_EVIDENCE_ABSENT` and `externalFinality:HOLD`. No new physical result may be inferred from a successful CI job.

## Actual hosted qualification — December 13, 2026

[BRACE v79 GitHub Actions run 49129557196](https://github.com/DavidWise01/convergence/actions/runs/49129557196) completed SUCCESS. The Node 22 and Node 24 ceremony and succession tests and a separately executed immutable source/report GitHub HTTPS double-read all completed SUCCESS. Node 22 recorded fifteen tests, fifteen passing, zero failing.

The real production inventory emitted `BRACE_V79_EXTERNAL_CEREMONY_EVIDENCE_ABSENT` with `independentWitnessAdmitted:false`, `physicalColdRecoveryVerified:false`, and `externalFinality:HOLD`.

No independent witness took part and no actual power interruption or recovered off-host retained checkpoint was verified. These results qualify synthetic cryptographic screening only, not physical recovery.

## Hosted qualification
Implementation committed; Node 22 and Node 24 matrix, live empty evidence readback and immutable HTTPS source verification must all finish SUCCESS before software screening qualification. An earlier unsuccessful test run, if any, remains part of historical evidence.

Independent custody: UNVERIFIED. Physical cold recovery: UNVERIFIED. External finality: HOLD.

**Hegemonic. Diodic. Temporal.**
