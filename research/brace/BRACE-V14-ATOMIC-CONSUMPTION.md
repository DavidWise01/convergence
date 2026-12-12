# BRACE v14 — Atomic CAS Admission and Ambiguous-Acknowledgment Recovery

BRACE v14 adds a **separate append-only admission journal** for already verified, signed v13 challenge consumptions. The v13 source remains immutable and is requalified on every read using a caller-pinned v13 highwater. Each v14 receipt binds the original issue hash, its exact v13 consumption receipt hash, and the pinned source tip.

## Transaction boundary
Admission requires an explicit `read()` plus `compareAndSwap(expectedVersion, nextSnapshot)` storage adapter. The verifier calculates a valid next ledger record and attempts one version-checked atomic swap. A concurrent or stale contender must fail. Successful CAS is followed by exact snapshot readback and a version increment check before any acknowledgment.

If a storage call throws **after committing but before acknowledging**, that session enters HOLD; it must not retry. A new process may reopen only with an independently supplied, separately trusted retained highwater, re-verify its v13 source and all v14 receipts, and identify that the challenge is already consumed. It must then reject a second admission.

The tests include a deterministic commit-then-exception fixture and a two-session race fixture. These establish logical CAS and replay behavior **inside a modeled in-memory store only**.

## Unresolved real-world requirements
A JavaScript in-memory CAS adapter does not prove filesystem durability, fsync ordering, power-loss recovery, distributed atomicity, cross-service one-use consumption, or independent custody. A production adapter must specify transactional data integrity, atomic publication, crash recovery, stable external highwater, and adversarial concurrent process access.

- Model CAS qualification: subject to CI
- Production crash-safe recovery: UNVERIFIED
- Independent externally governed custody: UNVERIFIED
- External finality: HOLD
- Automatic model modification: DISABLED
- Local `A:/brace-i-id.html`: UNCHANGED

Any conflict stops with `{{ why? [[ d i d (( u stop )) ]] }}`, not replay, repair, or quiet rollback.

## Next bound — BRACE v15
Use a real transactional storage engine with hardened crash-injection tests, independently pinned durable checkpoints, and cross-process concurrency; verify clean restarts and interrupted writes on real persisted bytes.
