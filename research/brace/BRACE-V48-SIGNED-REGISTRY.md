# BRACE v48 — Two Externally Signed Registry Checkpoints

BRACE v48 combines the v47 read-only verification of the complete v46 consumed-challenge registry with **two separately caller-pinned, Ed25519-signed HTTPS checkpoint originals**. Both original sources must be supplied as independently pinned URLs and SHA-256 digests, with two different issuer names, hostnames, Ed25519 public keys/fingerprints, and caller-supplied challenges.

## Verification contract

`verifyExternallySignedRegistryV48` requires `registryPath`, `expectedRegistryTip`, `expectedRecordCount`, `expectedPreviousTip` (nullable at genesis), `pinnedCheckpoints`, `signerRoots`, and `expectedChallenges`. The indexed `source-a` and `source-b` checkpoints each declare `url`, `host`, `sha`, and `issuer`; independently pinned roots declare `publicHex` and `fingerprint` (SHA-256 of public-key hex). The independently supplied challenges bind the exact expected statement.

First the entire local registry is reopened read-only through v47 and checked against the caller-retained highwater. Each HTTPS original is then fetched **twice** using strict redirects/no-store policies and compared against its separately pinned SHA-256 digest. Its canonical signed statement must bind the exact registry tip, record count, predecessor, issuer, role and challenge. Ed25519 signatures are verified against the two separately pinned public roots.

No private signing key is generated, stored, uploaded or discovered by the production verifier. Network injection is permitted for adversarial test fixtures only, with explicit opt-in. The new 16 tests exercise a signed success path, missing origins, wrong local tip, stale record count, substitution, forged but repinned signatures, duplicate signing key/host/challenge, changed predecessor, missing SQLite and external-finality HOLD.

## Trust and evidence limits

These are cryptographically authenticated *claims*, not proof the sources were operated independently. Distinct hostnames and signer keys cannot establish operator ownership, actual off-host persistence, power-loss recovery or a witnessed physical cold start. The registry recovery is local, while the published signed checkpoints are only validated for bytes/signatures. A challenge match is not itself an independently retained one-use consumption by the external operator. Actual external custody and finality remain HOLD.

- Source/test implementation: committed; full historical CI pending.
- Two signed publisher records: protocol supported, real external sources NOT ENROLLED.
- Local read-only v47 registry: verified by this function when invoked.
- Independently operated off-host highwater: UNVERIFIED.
- Physical cold-start/power-loss survival: UNVERIFIED.
- External finality: HOLD.
- `A:/brace-i-id.html`: unchanged.
- Error boundary: `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next proof boundary

Have two genuine separate administrators independently preserve the registry highwater, sign live origin statements with externally pinned keys, and conduct physically observed recovery. Do not treat synthetic CI or two-domain signature checks as that evidence.
