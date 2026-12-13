# BRACE v74 — Cross-Run Highwater and Independent Witness HOLD Gate

## Verified predecessor
The BRACE v73 CI run [49122370057](https://github.com/DavidWise01/convergence/actions/runs/49122370057) completed SUCCESS, including two runner observations and a third-job module inventory comparison. A second v73 CI run [49122430094](https://github.com/DavidWise01/convergence/actions/runs/49122430094) completed SUCCESS at a different Git commit. GitHub Pages run [49122441198](https://github.com/DavidWise01/convergence/actions/runs/49122441198) completed SUCCESS for the prior v73 report.

## v74 design
The pinned-input manifest `brace_v74_pinned_artifacts.json` names exactly those two run IDs, full commits, six GitHub artifact IDs, and SHA-256 digests of the downloaded artifact ZIPs.

The verifier `brace_crossrun_highwater_v74.py` performs fresh GitHub HTTPS reads with the Actions read token. It requires both runs to report completed SUCCESS at their exact commits, confirms artifact metadata (IDs, names, digest and non-expiry), downloads every referenced artifact ZIP, and compares the actual ZIP bytes with the pinned SHA-256 before reading the JSON inside. It validates each original v73 role A/B receipt and the respective third-job comparison, then tests agreement of the four module source-hash maps across **different historical workflow runs**.

If the recorded module maps agree, it constructs a *provisional* deterministic highwater checkpoint naming both run IDs, original commit hashes, artifact IDs, artifact ZIP digests, and the common four-suite module manifests. The predecessor checkpoint is explicitly null: this is the first proposed highwater, not a verified external succession chain. Its hash is verified after writing and reading back the JSON.

## Witness admission is not authorized
No independent external witness key, signed fresh challenge, one-use challenge consumption receipt, independently retained checkpoint readback, or physical cold-restart evidence has been provided. The program therefore records:

- `oneUseExternalChallengeConsumed: false`
- `independentWitnessSignature: null`
- `offhostRetainedCheckpointReadback: false`
- `physicalRecoveryProven: false`
- `retainedOrigin: GITHUB_ONLY`
- `externalFinality: HOLD`

No GitHub-hosted script is allowed to promote these flags to PASS on the basis of synthetic tests, GitHub data, or a self-declared independent domain.

## CI qualification
Fifteen adversarial unit tests reject reordered/duplicated runs, inconsistent source digests, altered or missing original receipts, false custody, mismatched comparisons, invalid manifests and false finality. Python 3.12 and Python 3.13 independently run those checks, authenticate GitHub's artifact API, verify actual artifact bytes, and save the resulting provisional checkpoint as a CI artifact. A separate job verifies the committed code and this report through commit-pinned HTTPS double-read.

**This establishes cross-run consistency only within GitHub's administrative domain**, not independent off-host finality.

Next boundary: require an external custodian enrolled with an independently verified public key, fresh origin-signed challenge and a durable one-use consumption record stored outside GitHub before accepting signed succession.

**Hegemonic. Diodic. Temporal.**
