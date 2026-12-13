# BRACE v72 — Commit-Pinned Runtime Test Execution Receipts

## Verified predecessor
BRACE v71 completed SUCCESS through GitHub Actions run 49120737082. The v71 Pages deployment 49120756528 also completed SUCCESS.

## Receipt design
`brace_runtime_receipt_v72.py` executes four actual Node.js test-process commands, one for each repaired runtime lineage:
- v52: `node --test research/brace/brace-external-highwater-v52.test.mjs`
- v54: `node --test research/brace/brace-recovery-originals-v54.test.mjs`
- v60: `node --test research/brace/brace-ci-admission-v60.test.mjs`
- v61: `node --test research/brace/brace-ci-diagnostics-v61.test.mjs`

The verifier generates a canonical JSON receipt including exact 40-character commit, GitHub run ID and attempt, SHA-256 hashes of the receipt generator and each tested source file, each command, observed exit code, execution duration and hashes of stdout/stderr. The receipt itself has a canonical SHA-256 checksum. A separate validation stage reads that JSON from the saved artifact path and compares it with the checkout's original bytes.

**This is an unsigned CI process observation, not a cryptographic attestation from an independent witness.** The hashes bind recorded contents and permit tamper detection against the checked-out source; they do not prove which modules Node loaded, prevent a privileged GitHub administrator from replacing both source and receipt, prove real operator independence, or establish physical custody.

## Test and publication gates
Fifteen adversarial fixture tests reject missing tests, duplicated suite records, command substitution, nonzero exit, invalid hashes, source mutation, malformed commit, digest tampering, timeout, false custodian signatures and false external finality. Fixtures are synthetic; the CI runtime job separately executes the real four Node test files.

The GitHub Actions workflow uploads `brace-v72-runtime-receipt.json` as a run artifact. An independent immutable-readback job checks the source and this document against commit-pinned HTTPS originals. A successful workflow establishes software execution at the reported runner—not external finality.

## Hosted execution evidence — December 13, 2026

GitHub Actions run [49121038676](https://github.com/DavidWise01/convergence/actions/runs/49121038676) completed **SUCCESS**, including both the real Node test-process job and the independent commit-pinned HTTPS source readback job.

The runtime job log records **15 adversarial tests passed**, **four Node test processes passed**, and exact readback of the saved canonical JSON receipt. The receipt is available in the run's `brace-v72-runtime-receipt` artifact:

- Artifact ID: `16679395699`
- Source commit: `358f61ebae40d4f2235ee3b674532170e8f7a56a`
- Receipt canonical SHA-256: `bfd5f53a5f02637baa40439511736b4798ab00c931bffac4ac3b9d2a1242e700`
- GitHub artifact ZIP digest: `sha256:7dbcd1ad51d3a8d45c551e1d008394dfc074a6233e5594ef874994e664362fd6` (different byte format from the JSON receipt)
- Four successful test-process observations, exit status 0 for each.
- External finality: HOLD.

Evidence limit: the runtime receipt hashes the pinned receipt generator, its regression tests, and the four directly executed Node test files. It is **not an independent measurement of all modules imported by Node**, nor a hardware/physical-custody attestation.

## Qualification
- Real Node execution: PENDING until hosted CI completes.
- Commit-pinned source readback: PENDING.
- Physical cold recovery: UNVERIFIED.
- Independent off-host custodian: UNVERIFIED.
- External finality: HOLD.

Next: verify hosted receipt artifact and actual Actions job conclusions; if any failure occurs, STOP and diagnose before claiming PASS.

**Hegemonic. Diodic. Temporal.**
