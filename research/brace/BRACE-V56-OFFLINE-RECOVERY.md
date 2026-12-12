# BRACE v56 — Offline Artifact Readback and Witness Claims

v56 screens two locally supplied recovery artifact files with exact independently caller-pinned SHA-256 digests, two Ed25519 signatures, unique claimed organizations and keys, plus an exact retained registry tip, consumed-challenge tip, epoch and ceremony nonce. Both evidence statements claim that a post-restart digest matched the artifact and a replay was rejected.

These remain **candidate claims**: inspecting static files, signatures, and claimed organization labels cannot prove there was a real power interruption, an independently administered witness, an authentic off-host immutable archive, or a durably consumed remote nonce.

## Qualification contract
- Source implementation and 13 adversarial tests committed; execution pending until observed.
- Node 22/24 matrix is restricted to local synthetic fixture tests.
- Actual independent custodians: NOT ENROLLED.
- Real power-cycle recovery and independent external finality: HOLD.
- Source published in Git; hosted Pages deployment requires a separately completed run.

## Next proof boundary
v57 should not expand synthetic assertions endlessly. Require a human-managed, separately controlled custodian enrollment, nonsecret immutable original, externally held trust anchor and witness-signed real power-off/restore event. Test replay rejection on an independent durable device; only then reassess external finality.

Hegemonic. Diodic. Temporal.
