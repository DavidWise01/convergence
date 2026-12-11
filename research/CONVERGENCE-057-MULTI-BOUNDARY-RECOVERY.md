# CONVERGENCE-057 — Four-Boundary Process-Exit Qualification

## Contract

CONVERGENCE-057 tests abrupt process termination at four **specific** SQLite transaction boundaries: `BEFORE_BEGIN`, `AFTER_BEGIN`, `AFTER_INSERT` (without COMMIT), and `AFTER_COMMIT`. Each test uses `os._exit` inside a separate child process and opens the same WAL/FULL ledger from the parent afterward.

The verifier requalifies original signed 055 evidence, which recursively checks 054 and all historical ancestors back to the pinned source enrollment. It requires an operator-supplied predecessor highwater and computes the unique signed successor commitment from the exact original. For a precommit exit the last committed tip must remain the original predecessor and the interrupted nonce must be absent. For a postcommit exit the exact signed successor must be present in the ledger, its commitment must equal the cryptographically computed successor, and two independent database connections must agree on the retained tip.

## Reproducible assertions

The 22-test suite verifies interruption before transaction initiation, after BEGIN, after INSERT without COMMIT, and after COMMIT. It tests retention of an earlier valid predecessor, rollback of uncommitted nonce, persistence of committed nonce, exactly one valid retry after interruption, rejection of retry after committed evidence, caller checkpoint contradictions, missing or altered original signed evidence, competing publication readback, stale predecessor or nonce, deleted retained ancestry, and nonpromotion of source authority.

The production verifier does **not** terminate processes, generate keys, commit candidates or deploy. Only tests invoke `os._exit`; source material is signed by locally controlled fixture keys.

## Evidence limitations

This qualifies SQLite process-exit atomicity in a GitHub Actions filesystem, not physical power interruption, independent-machine custody, disk durability or complete hardware recovery. The highwater is supplied by the caller rather than retrieved from separately governed custody. The HTTP publications in tests are localhost fixtures. External finality: **HOLD**. Independent custody: **UNVERIFIED**. Autonomous deployment: **DISABLED**. Original HJC-125/HJC-132 custody still unavailable.

## Reproduction

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive057 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-058

Introduce a separately pinned, externally supplied highwater checkpoint (and a correctly scoped signed original) for comparison across interruptions, plus stronger failure injection around transaction synchronization. No independent finality claim without authentic outside custody and original readback.
