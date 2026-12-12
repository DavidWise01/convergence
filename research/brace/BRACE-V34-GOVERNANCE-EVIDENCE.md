# BRACE v34 — Signed Governance Enrollment Evidence Over Live Original Readback

BRACE v34 introduces an explicit **governance enrollment evidence gate** over the verified BRACE v33 native HTTPS original-readback protocol. Two caller-pinned administrator signing roots authenticate canonical Ed25519 statements binding the exact custody role, claimed governance authority, operator identity, witness HTTPS origin, witness signing key/fingerprint, exact latest v32 original URL and SHA-256, retained v32 tip, and distinct challenge.

For each role, v34 checks the governance original by strict HTTPS exact-URL readback twice, requires identical bytes, SHA-256 and canonical original, and verifies a pinned administrator root Ed25519 signature. v33 requalification runs first, including all historical v32 and upstream signed custody records. Missing, altered, substituted or inconsistent evidence causes HOLD. A separate administrative root public key cannot be the identical key used by its associated witness.

**Evidence limitation:** The test fixture creates both administrator roots and witness roots in the same process and uses synthetic HTTPS fetch responses. An operator's signed statement or self-description does **not** prove separate administration. No real independently controlled witness services, off-host custody survival, live network witness retrieval, or independently verified cold restart is claimed. The GitHub HTTPS workflow verifies publication of this report, not witness custody.

- Cryptographic evidence-intake and regression suite: subject to CI.
- Live external witness services and verifiable independent operator ownership: UNVERIFIED.
- Independently retained off-host highwater and power-loss recovery: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Existing `A:/brace-i-id.html`: UNCHANGED.

On failure stop at `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next bound — BRACE v35

Admit only **real** published witness originals and independent out-of-band operator-root enrollment artifacts, record each operator's external retained highwater across process and physical-host restarts, and require human/auditor confirmation of administrative independence before allowing a finality transition.
