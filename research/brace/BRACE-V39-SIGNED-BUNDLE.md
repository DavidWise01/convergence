# BRACE v39 — External Signed Evidence Bundle Command

BRACE v39 provides a practical, read-only command for independently provided **witness enrollment manifest** and **auditor public-key pin**. It composes BRACE v38 cryptographic verification and BRACE v37 strict HTTPS original readback: seven original byte SHA-256 checks, Ed25519 validation of the auditor signed statement, exact six witness original URL/hash commitments, public-key fingerprints, and retained highwater.

```sh
node research/brace/brace-signed-bundle-v39.cli.mjs /path/to/manifest.json /path/to/auditor-public-pin.json
```

The auditor public pin file is a canonical JSON object with exactly `publicHex` and `fingerprint` (SHA-256 of the hex public key). No secret or private key is accepted. Supply both artifacts from trustworthy sources outside this repository; the command does not guess a location, synthesize keys, or enroll an operator. A missing input returns `status:"HOLD"` and exit code 2; network, signature, pin or original errors fail closed with exit code 1. Complete verification reports `status:"SIGNED_ORIGINALS_VERIFIED_FINALITY_HOLD"`. The output verifies the described bytes and signature only; it does not establish independent control.

The test suite uses generated, synthetic Ed25519 keys and injected HTTP responses, never genuine custody operators. It verifies both the success path and rejection paths. The complete historical regression remains required, and the GitHub HTTPS report-readback verifies this report only.

**Boundaries:** Independent auditor/administrator control: UNVERIFIED. Genuine physical cold-restart and off-host retention: UNVERIFIED. External finality: HOLD. Local `A:/brace-i-id.html`: UNCHANGED. Autonomous self-modification: DISABLED.

Stop on `{{ why? [[ d i d (( u stop )) ]] }}` with no automatic retry or trust promotion.
