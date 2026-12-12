# BRACE v25 — Operator-Signed Custody and Retained Highwater

BRACE v25 extends BRACE v24 authenticated service enrollment with **two operator-root-signed custody originals** that acknowledge the exact retained v23 SQLite checkpoint. It preserves all prior BRACE v1–v24 modules and adds a separate SQLite CAS custody journal.

## Protocol

Every signed operator statement includes its enrolled role and operator name, caller-pinned retained v24 checkpoint tip, exact source SQLite CAS version and full snapshot SHA-256, epoch, immediate previous v25 receipt hash, and one-use operator challenge. Two distinct authority roots from the v24 verified enrollment sign the respective originals. The verifier checks the original twice against a fixed HTTPS hostname and SHA-256, verifies canonical Ed25519 statements, and compares the signed records to exact fresh readback of the v23 SQLite source.

A new v25 receipt records both original URLs and SHA-256 pins. Each `reopen()` requalifies v24 (which requalifies v23), the exact retained source snapshot, and *every* historical signed operator acknowledgment, with unique challenge nonces and exact predecessor continuity. The v25 journal uses version-checked SQLite CAS and exact post-commit readback. A caller-pinned highwater is mandatory to restart a nonempty custody journal.

## Evidence boundaries

All signing roots, witness keys, and publication-original bytes are synthetic fixtures in one test process; real SQLite subprocess transactions are used. Passing adversarial tests does **not** prove independently administered operators, independent retention, physical power-cut durability, external challenge freshness, or finality. Live GitHub HTTPS checks establish the report's publication, not independent operator custody. Real external witness services have not been connected.

- Synthetic signed operator protocol: subject to CI qualification.
- Independent administrative ownership: UNVERIFIED.
- Independently retained highwater: HOLD.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

Any mismatch is contained at `{{ why? [[ d i d (( u stop )) ]] }}`, without automatic repair or alternate-branch approval.

## Next natural bound — BRACE v26

Implement explicit **independent operator checkpoint retention and recovery challenge responses** from actual external authority services, with out-of-band administrator enrollment, cross-host reads, and negative evidence for revoked services. Never infer independent custody from different keys, names, or simulated hosts.
