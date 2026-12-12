# BRACE v16 — Cross-Process CAS and Caller-Pinned SQLite Recovery

BRACE v16 extends the real SQLite WAL/transactional CAS engine from v15 without modifying earlier originals.

## Evidence added
Two *separate Python operating-system processes* compete to change the same expected SQLite version. Exactly one must receive `won: true`, the other `won: false`, and a new reader process must see exactly one committed version increment. The qualification includes eight independent repetition cases to exercise scheduling competition. Additional tests inject `os._exit(78)` between SQL UPDATE and COMMIT, or `os._exit(77)` immediately following COMMIT but preceding acknowledgment, and inspect actual retained SQLite data from a new process.

A separate **caller-controlled pin file**, not written by the transactional SQLite adapter, binds the v13 source tip, trusted receipt highwater and SQLite CAS version. Recovery refuses absent, malformed, stale, substituted or otherwise mismatched pins. The test pin is locally generated and is **not an independent administrative trust root**.

These checks supplement the full v1–v15 historical regression suite. Synthetic signing keys and memory-backed v13 fixtures are preserved in earlier tests.

## Limits
This is OS process-exit and competing-local-process evidence, **not** a physical power-loss test, cross-host distributed consensus, actual independently governed witness custody, durable pin integrity against an adversary controlling the same machine, or external finality. Production restart must receive the authoritative pin from a separate trusted custodian, not infer it from the SQLite file. The verifier cannot create its own custody authority.

- Process hard-exit qualification: subject to CI.
- SQLite CAS two-process race qualification: subject to CI.
- Independent custody: HOLD.
- Power-loss and cross-host correctness: UNVERIFIED.
- External finality: HOLD.
- Autonomous modification: DISABLED.
- Local `A:/brace-i-id.html`: UNCHANGED.

## Next bound — BRACE v17
Authenticate an actually separate pin-signing custodian with original signed highwater responses, then test independently hosted retention and recoverability across host interruption. Do not promote based on locally generated trust roots.
