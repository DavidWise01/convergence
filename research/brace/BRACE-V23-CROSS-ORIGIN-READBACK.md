# BRACE v23 — Cross-Origin Signed Witness Readback Gate

BRACE v23 extends v22 with a separately configurable HTTPS transport gate for two witness publication origins. The caller supplies exact distinct DNS hostnames, distinct pinned Ed25519 public keys and fingerprints, exact original SHA-256 digests, a trusted source v22 tip, a trusted source snapshot digest, and a source requalification callback. Every accepted checkpoint rechecks source highwater and both original signed witness statements.

## Protocol and refusal boundaries

Each signed witness original binds its role, v22 highwater, entire v22 source snapshot digest, exact checkpoint epoch and predecessor, role-specific challenge, and retained source tip. The verifier refuses duplicate signing keys and matching hostnames, redirects, changed response URLs, plain HTTP, credentials, fragments, query strings, overlong originals, changed bytes between the two reads, noncanonical signatures, conflicting hashes, stale predecessors, replayed challenges and unsupported signing keys.

The native HTTPS fetch adapter explicitly requests `redirect: "error"`, `cache: "no-store"`, and `credentials: "omit"`; only caller-allowlisted exact HTTPS origins are accepted. Real network production deployment must additionally enforce DNS and network-layer egress controls to defend against compromised DNS, redirects through infrastructure, and malicious hosts. The regression tests use a controlled transport adapter and do not perform independent live witness readback.

A separate SQLite CAS audit ledger records both original hashes and URLs and requires exact post-CAS readback. Its tip must be separately pinned on reopen. This protects against modeled rollback but does not itself create a separately administered checkpoint.

## What has *not* been proven

Different hostnames, certificates and signing keys do not demonstrate independent administrative ownership. In this qualification the original keys and transport bytes are created in the same test process. Neither genuine cross-host signers, external challenge issuance, independently retained highwater, physical power-loss durability, nor independent custody finality are established.

- Protocol test result: subject to CI.
- Real independently operated witness services: NOT CONNECTED.
- Independently retained highwater: HOLD.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Existing `A:/brace-i-id.html`: UNCHANGED.

Discrepancies enter `{{ why? [[ d i d (( u stop )) ]] }}`, without silent repair or promotion.

## Next natural bound — BRACE v24

Require an enrolled remote witness with independently documented administrator identity and separately retained highwater, then use live original signed responses and authenticated fresh external challenges across independently administered hosts. Until the actual sources can be verified, keep external finality on HOLD.
