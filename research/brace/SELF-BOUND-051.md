# SELF-BOUND-051 — The Authenticated Origin

Series: SELF 052 — The Authenticated Origin
Date: 2026-12-14
Status: TEST MODEL; independently operated source custody and external finality HOLD

## Advancement
The executable `research/brace/self_bound_051.py` introduces a separately provisioned trusted-root registry for signed operator enrollment records. Each enrollment binds a domain, endpoint identifier, issuer public key, signer epoch and source digest. Observer statements must be signed by the enrolled key, match the epoch and endpoint scope, and bind the same original source-byte digest. A separately supplied historical anchor checks accepted tip and highwater. Two valid but incompatible observations yield `HOLD_CONFLICT` with both claims retained in the result; two matching observations disagreeing with the expected anchor yield `HOLD_ANCHOR`.

## Locally observed test results
Sixteen tests passed using Python unittest with ResourceWarning treated as error on December 14, 2026. They cover successful matching observations, JSON portability, unknown/substituted root keys, changed enrollment, duplicate domain/endpoint, revoked and stale epochs, forged observation signature, replaced original bytes, conflicting histories retained, stale anchor, missing enrollment/observation and duplicate observation. Run:
`python -W error::ResourceWarning -m unittest research/brace/self_bound_051.py -v`
Dependency: `cryptography>=43,<50`.

## Strict trust limits
- The trusted root registry and separate historical anchor are inputs; this prototype does not authenticate their real-world establishment.
- All Ed25519 keys, observations and URLs are synthetic test fixtures. URLs are endpoint labels, not fetched live sources.
- Distinct domains and signatures do not independently demonstrate separate operators or independent acquisition.
- 'Revoked' epochs are verified against a supplied set, not a durably authenticated revocation history.
- No actual issuer enrollment ceremony, cross-session one-use challenge, process-exit recovery, remote custody signing or transaction has been added in this version.
- A SHA-256 match is byte equality against a configured digest, not a proof of historical truth.
- The companion artwork is illustrative, not an operational security measurement.

## Evidence and publication gate separation
1. Local tests: 16/16 PASS observed.
2. Exact-commit source readback: verify after GitHub commit.
3. Exact-commit GitHub CI: verify its actual run conclusion.
4. GitHub Pages: verify deployment for exact commit separately.
5. Independently operated custody and signed original anchor: HOLD pending third-party source evidence.

## Predecessor
SELF-BOUND-050 GitHub CI run 49301023952 and Pages run 49301018785 both completed success for commit af68e105d58975fe3efbbc642a58578736de12af.

## Next
SELF 053 — The Provenance Boundary: make original-source acquisition and enrollment independent of the candidate signer, and preserve changing authority epochs without losing original history.

IDENTITY: CONSERVED IN TEST MODEL
SIGNATURES AND EPOCHS: LOCALLY TESTED
INDEPENDENT OPERATOR CONTROL: HOLD
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
