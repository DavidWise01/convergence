# SELF-BOUND-070 — Julia Historical Fork

SELF 071. Bounded Julia trajectories are observational only. Two distinct synthetic Ed25519 witnesses can compute divergent Julia trajectories while retaining matching signed histories. Identical trajectories do not override conflicting signed tips or highwater.

SQLite append-only hash-chain fixture; independently supplied pin needed to detect truncation. No independent external custody, physical crash durability, or external finality.

Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_070.py -v`. 20 tests include mathematical validation, forged signatures, source alteration, duplicate refusal, retained forks, reopen, tampering and pinned truncation.