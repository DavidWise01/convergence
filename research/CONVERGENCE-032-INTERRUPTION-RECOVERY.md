# CONVERGENCE-032 — Local Highwater and Hard Process-Exit Recovery

**Objective:** verify fresh-process recovery across CONVERGENCE-031 SQLite WAL/FULL admission and a separately retained local atomic highwater file. This is not proof of independent external custody or hardware power-loss durability.

## Protocol and limitations

An explicit one-time initialization creates a local checkpoint at GENESIS only if the database is empty; no automatic reinitialization follows missing or tampered files. The checkpoint is canonical JSON containing schema, count and tip. Its replacement writes a temporary file, fsyncs it, atomically renames it within the same directory, then fsyncs that directory.

Before admission, the complete SQLite ledger is audited against the separately read checkpoint. On mismatch, recovery returns HOLD without repairing either side. Normal admission uses existing CONVERGENCE-031 Registry.admit and the independent CONVERGENCE-030 exact replay. After COMMIT, the new checkpoint is written and both are re-read.

The database COMMIT and checkpoint replacement are not one atomic cross-file operation. A hard exit in that gap leaves an advanced ledger and stale checkpoint. Recovery deliberately refuses admission or auto-reconciliation and returns HOLD.

## Process interruption

The subprocess terminates using os._exit(71) just before SQLite COMMIT via a transaction trace callback; os._exit(72) after COMMIT before checkpoint; or os._exit(73) after checkpoint replacement. Reopen the ledger and file in a fresh process to check rollback, divergence and successful readback respectively. This tests process termination, not physical power loss.

Fourteen synthetic controls: initial checkpoint, before-commit crash, after-commit divergence, after-checkpoint recovery, successful admission, nonce replay, pair replay, checkpoint deletion, checkpoint tamper, ledger rollback, duplicate checkpoint initialization, retry after interrupted precommit admission, substituted source bytes, and fresh-process readback.

## Run

Set PYTHONPATH to research/shadows029:research/shadows030:research/shadows031:research/shadows032.

- python -m unittest discover -s research/shadows032 -p test_*.py -v
- python research/shadows032/checkpoint032.py init DB.sqlite checkpoint.json
- python research/shadows032/checkpoint032.py recover DB.sqlite checkpoint.json
- python research/shadows032/checkpoint032.py admit DB.sqlite checkpoint.json SOURCE SOURCE_SHA CERT CERT_SHA NONCE none

## Boundaries

Historical HJC-125 joint rank: HOLD. Original HJC-132 archive: HOLD. Independent external highwater witness: HOLD. Hardware power-loss persistence: UNTESTED.

**Next CONVERGENCE-033:** introduce an external-domain checkpoint protocol and fail-closed reconciliation of pending post-commit acknowledgements.
