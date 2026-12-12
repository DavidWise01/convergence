# BRACE v33 — Strict Live HTTPS Readback Qualification of v32 Signed Highwater

BRACE v33 introduces a **production-capable native HTTPS readback gate** for the retained BRACE v32 signed originals. It requires an independently caller-pinned v32 highwater, two exact caller-pinned original URLs and SHA-256 digests, enrolled public keys, and known distinct source hosts. Before promotion, it reconstructs the BRACE v32 verifier with role-specific strict HTTPS transports and requalifies every signed historical original, including the complete v31 and earlier custody chain.

The live transport prohibits HTTP, unexpected hostname, redirects, changed final URL, opaque responses, non-200 responses, invalid length headers, oversized bodies and empty originals. Network fetches explicitly request `redirect: "error"`, `cache: "no-store"`, and `credentials: "omit"`; streamed payloads are capped before complete buffering. Each signed original is read twice and authenticated by v32's historical Ed25519 and SHA-256 checks. The most recent originals are then compared against a **separately supplied exact URL/SHA pin**, not a pin inferred from the local journal.

The production implementation uses native fetch when no test transport is supplied. The 19 adversarial v33 regression tests inject two synthetic fetch implementations backed by in-memory original bytes. They establish protocol behavior and failure gates, **not** successful live custody service connectivity. Real independent administration, external power-loss durability and finality remain unverified. The separate GitHub Actions HTTPS check validates this published report only.

- Historical BRACE v1–v33 regression: subject to GitHub Actions.
- Strict HTTPS transport logic: qualification subject to CI, simulated transport responses in tests.
- Live external witness original connectivity: NOT TESTED against genuine custody services.
- Independent administrators and off-host durability: UNVERIFIED.
- External finality: HOLD.
- Autonomous self-modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

All mismatches stop at `{{ why? [[ d i d (( u stop )) ]] }}`. A host separation label or different URL does not confer custody independence.

## Next natural bound — BRACE v34
Enroll actual separately operated witness endpoints and conduct authenticated live HTTPS signed-original readback, including independently retained checkpoints and cold-start tests. Do not promote external finality without verifiable operator independence and persistence evidence.
