# BRACE v74 — Cross-Run Highwater and Independent Witness HOLD Gate

## Verified predecessor
The BRACE v73 CI run [49122370057](https://github.com/DavidWise01/convergence/actions/runs/49122370057) completed SUCCESS, including two runner observations and a third-job module inventory comparison. A second v73 CI run [49122430094](https://github.com/DavidWise01/convergence/actions/runs/49122430094) completed SUCCESS at a different Git commit. GitHub Pages run [49122441198](https://github.com/DavidWise01/convergence/actions/runs/49122441198) completed SUCCESS for the prior v73 report.

## v74 design
The pinned-input manifest `brace_v74_pinned_artifacts.json` names exactly those two run IDs, full commits, six GitHub artifact IDs, and SHA-256 digests of the downloaded artifact ZIPs.

The verifier `brace_crossrun_highwater_v74.py` performs fresh GitHub HTTPS reads with the Actions read token. It requires both runs to report completed SUCCESS at their exact commits, confirms artifact metadata (IDs, names, digest and non-expiry), uses the configured retrieval mode to obtain every referenced artifact, and validates original ZIP SHA-256 only when using direct authenticated ZIP-byte retrieval; the successful GitHub Actions artifact-download path validates extracted JSON content without an independent ZIP rehash. It validates each original v73 role A/B receipt and the respective third-job comparison, then tests agreement of the four module source-hash maps across **different historical workflow runs**.

If the recorded module maps agree, it constructs a *provisional* deterministic highwater checkpoint naming both run IDs, original commit hashes, artifact IDs, artifact ZIP digests, and the common four-suite module manifests. The predecessor checkpoint is explicitly null: this is the first proposed highwater, not a verified external succession chain. Its hash is verified after writing and reading back the JSON.

## Hosted qualification and original error — December 13, 2026

The initial BRACE v74 run [49123619958](https://github.com/DavidWise01/convergence/actions/runs/49123619958) **FAILED** in the live historical-artifact download step: GitHub REST returned HTTP 401. All fifteen synthetic adversarial tests had passed, and pinned source readback succeeded. The original failure remains part of the historical CI record.

The workflow was corrected to use `actions/download-artifact@v4` with exact historical run IDs and artifact names. The verifier still validates the JSON receipts' canonical hashes, run IDs, commits, roles, original comparisons, source manifest hashes, monotonically increasing highwater and four-suite continuity. **The corrected workflow consumes the action-extracted JSON receipts, not the original ZIP bytes. Its Python verifier does not independently recheck the pinned artifact ZIP SHA-256 hashes.** The pinned IDs and ZIP digests remain in the input manifest as reference evidence, but ZIP integrity is delegated to the artifact download action.

Corrected GitHub Actions run [49123698887](https://github.com/DavidWise01/convergence/actions/runs/49123698887) completed **SUCCESS**. Both Python 3.12 and Python 3.13 jobs independently performed the cross-run verification, passed all fifteen adversarial tests, and generated the exact same canonical provisional checkpoint SHA-256:

`e78ac82d5fa97d3c45f76014ca94f9ef7c232e1d558b57b39b142e415eacb74a`

The retained *GitHub-only* highwater run ID is `49122430094`. Module inventories agreed across the two historical runs, with 15 modules for v52, 15 for v54, 3 for v60 and 3 for v61.

- Python 3.12 provisional checkpoint artifact ID: `16679829400`; artifact ZIP digest `sha256:010aa4004c1806a4a5df47bd4dfb8c25e3ee2a4bab7281be94329c56fb39d85c`.
- Python 3.13 provisional checkpoint artifact ID: `16680415631`; artifact ZIP digest `sha256:0428093e13d2f34993798d67dd2818a2822b09a73e282d56a455a7e7d5248773`.
- Both jobs' **JSON checkpoint** hashes matched; differing ZIP archive digests are not a checkpoint-content mismatch.

External witness signature: NOT PRESENT. Off-host checkpoint readback: NOT PROVEN. Physical cold recovery: UNVERIFIED. External finality: HOLD.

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
