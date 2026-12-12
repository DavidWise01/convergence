# BRACE v15 — SQLite Transactional CAS and Hard-Exit Recovery

BRACE v15 adds a Python 3 standard-library SQLite CAS backend and a Node.js adapter compatible with BRACE v14's append-only signed-consumption admission. Every storage command uses a **fresh Python process**, opens SQLite in WAL mode with `synchronous=FULL`, and executes CAS under `BEGIN IMMEDIATE`. The ledger is stored as complete JSON snapshot plus monotonically increasing version. A stale contender gets a negative CAS result rather than overwriting the history.

## Hard-exit qualification

A distinct Python storage process is forcibly terminated with `os._exit(78)` **before COMMIT** or `os._exit(77)` **after COMMIT but before acknowledging**. The next process reads the actual SQLite database bytes. Before-commit termination must recover the old version; after-commit termination must recover the committed version. The v14 adapter also requalifies its source v13 signatures and requires a separately pinned retained tip before reopening admitted histories; duplicate admission of the signed issue is rejected after restart.

The backend uses real files and SQLite transactional journaling. This is an advance beyond v14's memory-only CAS. The tests are **process hard exits**, not simulated callback exceptions.

## Actual evidence boundaries

- SQLite configured for WAL and FULL synchronous; protocol qualifies transactions under the tested filesystem/runner behavior.
- No claim is made for power-cut survival, hardware cache correctness, drive failure, NFS consistency, or crash consistency on other platforms.
- A separate trusted caller highwater remains mandatory. The SQLite database is **not** itself an independent highwater witness.
- The v13 signed source in regression tests is still synthetic and memory-backed. External administrator governance is UNVERIFIED.
- Cross-service exactly-once execution, independent custody and production backup/restore are NOT proven.
- The local `A:/brace-i-id.html` has not been modified.
- External finality remains **HOLD**, and autonomous self-modification stays disabled.

## Next natural bound — BRACE v16

Qualify cross-process competing CAS with independent host-side highwater pins, long-running process restarts, additional hard-exit injection windows, and real cross-service evidence. Independent custody must remain HOLD absent proof of separately controlled administrators.
