# BRACE v38 — Independently Pinned Auditor Signature Intake

BRACE v38 extends v37's seven-original byte readback with **cryptographic verification of the auditor's Ed25519 signature**, bound to six exact witness original URL/SHA pairs, both pinned witness public keys/fingerprints, and the retained highwater.

The auditor public key and SHA-256 fingerprint are supplied independently from the v36 manifest. The auditor's published original is doubly fetched through the strict HTTPS transport, and the v37 validator first checks the original bytes and all seven digest commitments. The verifier then validates a canonical JSON signed envelope under the caller-pinned auditor key and compares each signed original, witness key and highwater against the manifest's exact content. A changed signature, repinned forgery, wrong source, absent original, changed transport, or incorrect auditor root fails closed.

## Exact evidence boundary

The v38 fixture signs its audit original under a locally generated test key and uses injected synthetic HTTP responses. This tests signature rejection and exact source binding; it **does not** prove that an auditor is independent or that either witness has been separately administered. Even a real signed auditor statement would require a separate real-world trust assessment. No production operator keys or URLs are created or enrolled by this module.

- v1–v38 regression qualification: subject to CI.
- Auditor Ed25519 signature under an independently caller-pinned key: implemented.
- Real live independently controlled auditor and witness services: UNVERIFIED.
- Actual physical cold restart and independent custody: UNVERIFIED.
- External finality: HOLD.
- Automatic self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Failures stop at `{{ why? [[ d i d (( u stop )) ]] }}`.

## Next natural bound

Obtain independently governed public signing keys for a real auditor and two real witness operators, and perform live original readbacks plus an externally audited cold-start recovery. Never infer independent operators or physical retention from two distinct keys, hostnames, or signatures alone.
