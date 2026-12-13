# BRACE v77 — Out-of-Repository Recovery Evidence Intake

## Verified predecessor
BRACE v76 completed SUCCESS in GitHub Actions run 49127286955. The latest v76 Pages deployment run 49127295009 completed SUCCESS. The GitHub-only v74 provisional checkpoint remains `e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`.

## New implementation
`brace_offline_evidence_v77.mjs` screens an Ed25519-signed recovery acknowledgment linked to an exactly hashed retained byte file and a pinned external witness SPKI fingerprint. It requires strict schemas, matching witness/checkpoint/challenge identity, a bounded fresh signing interval, and an exact Ed25519 signature. The result always states that the external key control, actual off-host retention and physical cold recovery are unverified.

`brace_offline_intake_v77.mjs` is the offline command-line entrypoint. With no external inputs it checks the current, empty v75 evidence inventory and reports `NO_INDEPENDENT_EVIDENCE_SCREENABLE`. In optional dossier mode it accepts absolute `--anchor`, `--recovery` and `--retained` file paths outside the repository and a `--now-ms` clock. Paths within the Git repository and symlinked evidence files are rejected. This provides a way to inspect supplied bytes; file location alone does **not** prove independent administration or outside provenance.

The trust-anchor input has an explicit `OPERATOR_OUT_OF_BAND_UNVERIFIED` label. It cannot be promoted to independently verified custody by modifying the local manifest. A valid synthetic signature remains an unadmitted, untrusted observation.

## Hosted qualification — December 13, 2026

[BRACE v77 Actions run 49128389902](https://github.com/DavidWise01/convergence/actions/runs/49128389902) completed **SUCCESS** on Node 22 and Node 24; the separate commit-pinned source double-read also completed SUCCESS. The Node 22 job logged **15 tests passed, 0 failed**. The live, empty evidence-inventory command returned:

`NO_INDEPENDENT_EVIDENCE_SCREENABLE`

It explicitly reported `independentWitnessAdmitted:false`, `physicalColdRecoveryProven:false`, `externalFinality:HOLD` and seven missing external evidence fields. This is a software gate PASS with correct admission refusal, not a successful outside-custodian admission. No independent trust anchor, witness original or physical cold-recovery evidence was provided.

## Tests and gates
Fifteen Node tests examine signature verification, key substitution, fingerprint mismatch, retained byte mutation, checkpoint substitution, time bounds, unexpected schemas, path traversal, symlink rejection and missing live evidence. GitHub CI executes Node 22 and 24 plus pinned original-source HTTPS double-read. The real empty witness inventory is evaluated separately from synthetic signatures.

## Qualification truth boundary
Software tests: PENDING hosted execution.
Independent witness public key verified out of band: NO.
Authentic off-host retained checkpoint independently fetched: NO.
Durable one-use challenge consumed outside GitHub: NO.
Physical cold recovery witnessed: NO.
External finality: HOLD.

## Next
For a real custody attempt, obtain a witness's verified key fingerprint through an out-of-band channel and retrieve its signed record and retained checkpoint bytes from a separately controlled storage location. Admission requires independent authentication and retained highwater evidence outside this software intake; do not treat a CLI PASS as external finality.

**Hegemonic. Diodic. Temporal.**
