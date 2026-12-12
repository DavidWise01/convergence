# BRACE v50 — Signed Challenge-Consumption Succession

## Source-level boundary
The read-only `screenWitnessSuccessionV50` checks that two canonical Ed25519-signed successor statements bind a distinct custodian identity, independently caller-supplied prior receipt digest, trusted v49 registry highwater, explicitly pinned epoch, and fresh challenge. It first runs the v49 candidate-evidence screen. The signer roots must be pinned independently of the signed statements being inspected.

It refuses unsigned, forged, noncanonical, duplicate-root, wrong-predecessor, wrong-epoch, wrong-highwater and stale-challenge candidate materials. The protocol is observation-only: it cannot prove that a signer actually consumed a challenge durably, that a predecessor receipt exists off-host, or that an operator survived power loss.

## Qualification contract
- Source: committed to `main`.
- Adversarial regression: twelve newly authored tests; CI result must be observed before any PASS statement.
- CI: Node 22 and Node 24 separate jobs with immutable report/source readback.
- External witness administration: UNVERIFIED.
- Off-host challenge consumption and replay resistance across restarts: UNVERIFIED.
- Genuine cold recovery: UNVERIFIED.
- External finality: HOLD.

## Next proof boundary
Durable, independently administered one-use challenge consumption requires real custodians; each must preserve an atomic consumption registry and a predecessor highwater outside the verifier's trust domain. A new process must independently read those stored bytes after a documented shutdown and refuse the replayed challenge, with original witness signatures and a separately retained immutable checkpoint. Local fixtures, signed claims, and GitHub-hosted commits cannot substitute for these receipts.

Error boundary: `{{ why? [[ d i d (( u stop )) ]] }}`.

Hegemonic. Diodic. Temporal.
