# BRACE v37 — Operational External-Witness HTTPS Readback

BRACE v37 adds a usable, read-only network verification command to the BRACE v36 onboarding manifest. It does **not** generate witness keys, assign custody operators, invent independent witnesses, or promote external finality.

## Run with an externally supplied manifest

```sh
node research/brace/brace-live-probe-v37.cli.mjs /path/to/external-witness-manifest.json
```

An absent manifest prints machine-readable `externalFinality:"HOLD"` and exits 2. Invalid, unavailable, changed or unpinned originals fail closed with a diagnostic on stderr and exit 1. A completed readback emits `status:"READBACK_VERIFIED_FINALITY_HOLD"` with the seven verified URL/SHA pairs. This means **bytes match caller-supplied pins, not that signed statements were validated or that independent custody exists.**

The manifest follows `BRACE/LIVE-WITNESS-ENROLLMENT/v36` and must be provided externally rather than fabricated by this repository. Native HTTPS fetch is used in normal operation. The probe retrieves exactly seven public originals—each witness's checkpoint, governance and restart records, plus one external audit record—twice, rejecting changed final URLs, redirects, missing responses, oversized bodies and byte-level equivocation. The raw response bytes are SHA-256 hashed and compared against the immutable manifest pins. It also verifies that each claimed Ed25519 public-key fingerprint matches the pinned public key.

## Trust boundary

The readback probe is not the v35 signed-original chain verifier; it verifies seven original byte digests, not their Ed25519 signatures. A matching digest is only meaningful if the digest was independently established beforehand. Auditor identities, physical restarts, independent administrators, durable off-host retention and external finality all remain unverified. The GitHub workflow does not contact real custody services and uses injected synthetic HTTP responses to test refusal behavior. No provenance beyond what the caller actually provides is inferred.

- v36 manifest shape, exact public key fingerprint, seven original SHA-256 pins: checked.
- Genuine external endpoints: not connected in CI.
- Ed25519 chain signatures: **not verified by v37 alone**; use BRACE v35/v36 with actual historical configurations.
- Physical cold restart: UNVERIFIED.
- Independent operator control: UNVERIFIED.
- External finality: HOLD.
- `A:/brace-i-id.html`: unchanged.

On error: `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next externally grounded step

Acquire two separately controlled witness service hosts with independently recorded original public keys and SHA-256 pins plus an external audit artifact. Run the CLI against those real originals, and separately run the complete v35 signed-history verifier using the caller's independent highwater. Do not equate matching HTTPS readback bytes with independence.
