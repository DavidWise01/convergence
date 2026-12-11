# CONVERGENCE-056 — Pre-COMMIT Interruption and Original Signed-Receipt Recovery

## Goal

Qualify a real **in-flight, uncommitted SQLite transaction interruption**. Unlike CONVERGENCE-055's post-COMMIT process exit, CONVERGENCE-056 explicitly leaves an inserted 055 signed-reconciliation candidate uncommitted and invokes `os._exit(77)` in a child process. A new process reopens the SQLite WAL/FULL database, compares it to the operator-provided previously committed highwater and verifies that the interrupted candidate did **not** survive.

## Source and ancestry constraints

Before reporting successful recovery, the read-only CONVERGENCE-056 auditor re-executes the original signed 055 verifier, including the original 054 recovery, signed 053 enrollment, historical originals and pinned HTTP(S) readbacks. It then reopens the exact SHA-256-pinned original signed 055 receipt, validates its signature, and binds the candidate's nonce, ordinal and predecessor to the operator-supplied trusted highwater. It requires two separate SQLite connections to return the same original audited highwater. The interrupted nonce must be absent from committed history.

A changed signed original, stale operator tip, missing historical file, publication disagreement, forged retained signature, consumed nonce or conflicting predecessor results in HOLD. The auditor does not commit a candidate; after qualified recovery the normal 055 one-use signed admission path can be invoked once. That subsequent transaction remains subject to the existing 055 authenticated predecessor and signature checks.

## Actual process-interruption experiment

A Python child opens the real 055 SQLite database, starts `BEGIN IMMEDIATE`, appends an original signed-reconciliation record **without executing COMMIT**, writes a marker that proves the INSERT finished, and calls `os._exit(77)` without closing the connection. The parent checks the expected exit status and the marker, opens a fresh connection and verifies that the last committed tip and count remain unchanged. The suite repeats the process after a fully committed predecessor, and demonstrates that retrying the original signed candidate once after recovery works.

These tests show **process-level crash atomicity for uncommitted SQLite transactions on a CI filesystem**. They do not establish durability against sudden machine power loss, hardware write-cache failure, disk corruption or external-administrator independence. The marker is a local test artifact, not a remotely retained witness. Local fixture keys and loopback HTTP never constitute real third-party custody.

## Qualification

24 tests verify full original readback, committed predecessor preservation, first-in-flight and second-in-flight `os._exit` rollback, qualified single replay-free retry, stale or missing originals, false trusted highwater, corrupted earlier signatures, competing remote publication, deleted history, and explicit lack of power-loss finality.

The GitHub Actions workflow runs in Python 3.12 and 3.13 and separately fetches this exact report from an immutable commit over pinned GitHub HTTPS. The signed custody chain remains `independent_custody=UNVERIFIED`, `external_finality=HOLD`, and `deployment=HOLD`.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive056 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-057

Interruption at every admission boundary before and after SQLite commit, comparison of a separately held trusted external checkpoint, and exact recovery across genuinely independent administrators. Do not promote the system to independent finality without externally sourced, demonstrably separately governed evidence.
