# CONVERGENCE-062 — Dual Original Custody Chains and One-Use Succession

## Protocol

CONVERGENCE-062 requires **two separately supplied CONVERGENCE-061 original signed custodian checkpoints** before retaining a successor. Both branches independently re-execute 061, including signed 060 through 047 historical ancestry and each branch's original enrollment, canonical SHA-256-pinned checkpoint and two live remote readbacks.

The sources must agree byte-for-byte on their upstream signed 060 parameters and retained highwater, including the same original 060 proof digest. Five public-key pins (the historical 060 key, the two 061 enrollment authorities, and the two 061 custody witnesses) must all be distinct, with separately claimed enrollment/custodian domains. Divergent historical highwater, missing original, substituted signature or inconsistent original evidence returns HOLD.

On verification the resulting 062 receipt carries **both complete signed 061 original checkpoint documents**, not just their reported success flags. Its SQLite WAL/FULL ledger requires a caller-pinned 062 predecessor highwater, one-use nonce, exact ordinal and matching signatures on the two retained originals. Auditing the ledger after restart repeats signature verification for each original retained checkpoint and refuses changed highwater, missing records, corrupted signatures or competing predecessors. Re-reading remote publication and the full 047–061 chain is required for a fresh **qualification**, not promised on local 062 ledger-only audit.

## Boundaries

The 16-case test suite constructs synthetic originals for two 061 custodians, verifies equality of exact historical 060 tip and source digest, accepts a valid dual proof, rejects forged/missing first or second originals, distinct-key substitutions, competing historical tips, replay, truncation and retained-signature mutation, and admits two correctly linked 062 successors.

The test signers and HTTP servers are controlled by the same local test process. Key/URL diversity and declared administrative domains **do not prove independent institutional or physical custody**. A separately administered witness, original production enrollment, external retained highwater and real power-loss recovery remain HOLD. Finality stays HOLD and autonomous deployment is disabled.

## Reproduce

```sh
PYTHONPATH=research/recursive040:research/recursive041:research/recursive043:research/recursive044:research/recursive045:research/recursive046:research/recursive047:research/recursive048:research/recursive049:research/recursive050:research/recursive051:research/recursive052:research/recursive053:research/recursive054:research/recursive055:research/recursive056:research/recursive057:research/recursive058:research/recursive059:research/recursive060:research/recursive061:research/recursive062:research/shadows037:research/shadows038:research/shadows039 python -m unittest discover -s research/recursive062 -p 'test_*.py' -v
```

## Next bound — CONVERGENCE-063

Add externally anchored, separately retained challenge-consumption highwater to both original custody domains, and refuse one-use succession if either independent custodian's retained original cannot be re-read after restart. Do not fabricate outside administration.
