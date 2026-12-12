# BRACE v40 — Dual-Origin Auditor Root Readback and Signed-Original Consumption

BRACE v40 requires **two separately configured public HTTPS source URLs**, on different hostnames, containing the exact same canonical public auditor root record. Each origin is double-read and checked against a caller-supplied SHA-256 pin. Both originals must agree exactly on the named auditor, Ed25519 public key and its SHA-256 fingerprint. The agreement is then passed to the existing BRACE v39 verifier, which checks seven original public documents, an auditor Ed25519 signature, and its six exact witness commitments.

## Inputs

- An externally supplied BRACE v36 witness manifest.
- A dual-source provenance object with exact `source-a` and `source-b`, each containing `url`, `host`, and `sha` fields, pinned independently of fetched bytes.
- Each source serves canonical JSON with exactly `auditor` and `root` fields; `root` has `publicHex` and `fingerprint`.

For an empty or absent manifest/provenance, return explicit `HOLD`. Reject same-host URLs, missing originals, changed bytes, redirects, conflicting roots, wrong auditor identity, changed witness sources, and forged or mismatched original signatures. The same immutable original content from different hosts naturally has the **same SHA-256 digest**; same-hash content is expected, not a security failure.

The validator uses native HTTPS in production and injected in-memory transport for CI adversarial tests. The test fixtures are synthetic, including the auditor key and all witness originals. Different public-source hosts and matching public-key records do not establish that independent administrators control those hosts. No physical power loss, independent off-host retention or cold restart was performed.

- Historical BRACE v1–v40 regression: subject to GitHub Actions.
- Independent origin administration: UNVERIFIED.
- Genuine custody retention and physical restart: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

On error: `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next bound

Obtain independently governed real-world witness and auditor sources with corroborated operator ownership, externally pinned roots, and physical cold-start replay evidence. Keep the signed verification layer distinct from the legal/administrative independence question.
