# CONVERGENCE-042 — Cross-Process Differential Replay and Immutable Rejection Evidence

## Objective

Extend the user-defined brace (`i`), box (`id`), toroid (`sid`) recursive improvement controller from one deterministic evaluation to repeated fresh-process verification. The system distinguishes a proposed improvement from a reproducible result. No source code, prompts, runtime models or deployment targets are changed.

## Protocol

The CONVERGENCE-040 accepted-plan receipt is serialized as canonical pinned JSON and must retain its original digest, parent baseline, candidate hash and gate identity. The 041 evaluator loads only SHA-256-pinned bounded JSON lookup functions and an exact pinned test suite. It never executes user-supplied candidate code.

The 042 coordinator performs one evaluation itself, then starts two distinct Python subprocesses with a fixed worker042.py entrypoint, no shell and a finite timeout. Each subprocess independently reloads the frozen plan, baseline, candidate and tests, and emits canonical JSON result bytes. Three reports must match byte-for-byte in substance and verify their exact SHA-256 evidence commitments.

A mismatch, unavailable worker, timeout or malformed output forces matching=false and qualified=false. Failure results are preserved as first-class evidence, not erased or silently promoted.

A SQLite WAL/FULL append-only ledger retains canonical replay receipts including worker result digests, fixed plan snapshot digest, disposition and NON_EXECUTED status. The consumer provides a trusted previous tip on every admission and must reject replays, history deletion against highwater and competing branches.

## Security and evidence boundaries

- Two child processes on one GitHub Actions runner do not establish separate organizational custody or an independent scientific reproduction.
- Local process replay demonstrates deterministic results only for bounded JSON lookup fixtures. It is not arbitrary candidate program execution or actual recursive model training.
- Rejected results can be archived but never promoted by this module.
- Human-signature approvals from 041 continue to authorize PLAN_REVIEW_ONLY, not automatic deployment.
- Test mutation scenarios never grant the controller a way to alter its own source.
- Original HJC-125 reconstruction and independent external finality remain HOLD.

## Tests

24 controls cover separate subprocesses, agreement with parent, nonexecution, pin corruption, proposal/receipt tampering, critical regression, failed worker retention, mismatched worker, successful and failed archives, nonce replay, stale highwater, erased history, corrupted commitments, fabricated rejection evidence, process timeout, invalid gain threshold, subprocess unavailable and noncanonical snapshot.

Run:

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive042 python -m unittest discover -s research/recursive042 -p 'test_*.py' -v
```

Dependency: `cryptography>=46,<47` for imported CONVERGENCE-041 Ed25519 verification.

## Next natural bound — CONVERGENCE-043

Controlled environment-diverse deterministic evaluation, signed independent reviewer receipts and exact mismatch preservation. Any actual execution or deployment must require a separately granted authority and a safe rollback plan.
