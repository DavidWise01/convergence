# BRACE v36 — Real-Witness Enrollment Readiness and Fail-Closed HOLD

BRACE v36 is an operational onboarding boundary, **not another synthetic claim of independent custody**. It introduces a machine-checkable public evidence manifest identifying two witness operators, their externally provided HTTPS origins, pinned witness Ed25519 public keys and fingerprints, and the exact signed checkpoint, governance, and restart original URL/SHA-256 commitments. An external auditor source and its SHA-256 commitment must also be supplied.

The validator refuses undocumented or placeholder endpoints (including `example.com`, `example.org`, `example.net`, `example.edu`, `localhost`, and private fake hostnames), duplicate operator labels, reused public signing keys, non-HTTPS originals, missing SHA pins, identical audit and witness hostnames, malformed manifests, and any self-declared independent-operator approval. The external audit marker is deliberately required to remain `independenceReviewed:false`, since a machine-readable manifest cannot establish real-world independent control.

When a complete runtime BRACE v35 configuration and an onboarding manifest are both available, the v36 gate requires the manifest to agree exactly with the pinned v32 retained tip, v32 original URLs/digests, v34 governance original URLs/digests, and v35 restart original URLs/digests, then invokes v35's original-signature qualification chain. Even when those cryptographic checks pass, external finality remains **HOLD**, pending genuine independently corroborated custody and physical restarts. Without actual external sources the gate returns explicit missing-enrollment HOLD rather than inventing witnesses.

The v36 CI regression uses synthetic manifest strings only to test rejection behavior. It does not connect externally administered custody hosts and **does not verify independent administrators or power-loss survival**.

- Historical BRACE signed-ledger chain: preserve and rerun.
- Real external witness enrollment: NOT PRESENT in automated fixture.
- Independent administrator ownership and physical cold restart: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- `A:/brace-i-id.html`: UNCHANGED.

Stop on `{{ why? [[ d i d (( u stop )) ]] }}` if any provided proof does not match.

## Next practical action

Obtain independently supplied public keys, genuine immutable signed original URLs and corresponding SHA-256 digests for *two* independently controlled witness services; obtain a separate auditor's attestation. Then run real verification with authenticated off-host persistence and cold-start evidence. Never infer independent control from domain names alone.
