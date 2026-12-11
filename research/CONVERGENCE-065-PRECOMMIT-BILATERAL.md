# CONVERGENCE-065 — Authenticated Pre-COMMIT Interruption and Bilateral Highwater Recovery

## Contract

CONVERGENCE-065 adds explicit **pre-COMMIT** process interruption at either custodian journal, extending CONVERGENCE-064's post-A-commit/before-B-acknowledgment test. The production verifier is read-only and relies on the exact original 064 qualified historical chain: complete 062 dual-custodian source readback, retained signed A/B consumption originals, independently supplied trusted journal highwaters and two separate SQLite readbacks per witness.

Three explicit boundary classes are supported: `BEFORE_A_COMMIT` (neither signed receipt retained), `AFTER_A_BEFORE_B_COMMIT` (A retained; B not retained), and `AFTER_B_COMMIT` (both retained). The verifier rejects boundary labels inconsistent with the observed signed original records and independently pinned journal tips. `reconcile` requires the bilateral state and then invokes the full CONVERGENCE-064 reconciliation; it cannot promote an uncommitted original to proof of consumption.

## Real process-level interruption tests

The suite launches a child interpreter which authenticates its existing signed original through the standard witness ledger, starts `BEGIN IMMEDIATE`, executes the SQLite receipt INSERT, writes a marker proving the INSERT executed, then invokes `os._exit(81)` **without COMMIT**. A fresh parent-side database connection verifies the uncommitted row is absent and that any earlier committed receipt remains intact.

One sequence interrupts A pre-COMMIT; the caller observes `INTERRUPTED_HOLD`, authenticates and consumes A's original through the standard path, then consumes B and reconciles. Another commits A first, interrupts B pre-COMMIT and verifies `INTERRUPTED_HOLD`; only separately consuming B's original signed receipt permits reconciliation. Replay, stale trust pins, deleted A history, missing B originals and misleading boundary claims are rejected.

## Qualification limits

All cryptographic source keys, publication endpoints and SQLite files in CI are fixture-controlled. An abrupt **process** exit is not physical power-loss testing, distributed transactional atomicity, external administration, hardware durability or proof of an independent custody domain. The production verifier performs no signing, process exits, compensation, automatic retry, model modification or deployment. Without an actually separately operated custodian and original outside highwater, independent finality remains HOLD.

`independent_custody=UNVERIFIED`, `external_finality=HOLD`, `deployment=HOLD`.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/recursive063:research/recursive064:research/recursive065:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive065 -p 'test_*.py' -v
```

## Next natural bound — CONVERGENCE-066

Make cross-session custody recovery require genuine independently administered highwater witness inputs and signed external issuance, and explicitly deny absent outside originals. Do not promote synthetic fixtures into actual custody.
