# SELF-BOUND-036 — The Autonomous Convergence: SQLite Transaction and Restart Prototype

Series: SELF 037 — The Autonomous Convergence
Date: 2026-12-13
Status: LOCAL EXECUTABLE PROTOTYPE, NOT PRODUCTION AUTONOMY OR INDEPENDENT CUSTODY

## What was implemented
The Python module `research/brace/self_bound_036.py` extends the SELF-BOUND-035 in-memory toy with a small SQLite state/receipt store. It stores an accepted identity/state/resource/ordinal/tip and a sequence of SHA-256-linked receipt rows. `BEGIN IMMEDIATE` guards a single proposed transition; the receipt, accepted tip and resource balance change in one SQLite transaction. `PRAGMA synchronous=FULL` is requested. On re-opening, the module checks accepted-state serialization and the complete retained receipt chain, and refuses missing/deleted/altered rows. A UNIQUE nonce forbids simple cross-session replay.

## Observed local tests
Executed `python -m unittest /mnt/data/self_bound_036.py -v`. Thirteen tests passed, covering initial state, accepted commit and reopen, cross-session nonce replay, second successor, stale expected tip, unauthorized change, absent evidence flag, insufficient reserve, invalid numeric inputs, injected precommit failure rollback, altered state, altered receipt parent, and deleted historical row.

These are container-local tests before committing the source. CI is a separate gate.

## Important security limits
- `authorized` and `evidence_verified` are caller-supplied booleans; they do NOT validate actual identities, signatures, witness independence, revocation or consent.
- SHA-256 within the same writable SQLite database is corruption/tamper detection for some modifications, NOT resistance to an attacker who can rewrite both data and digests.
- The receipt records commit to successor state digests, but source bytes and original event data are not independently archived here.
- SQLite transaction rollback on a deliberately raised exception is NOT a power-loss crash injection, filesystem durability proof, independent backup, or multi-host recovery.
- No hardware resource measurements, autonomous agents, distributed consensus, public web service or independent custody are implemented.
- The pictured recovery times, reliability numbers and claims of completed autonomy are illustrative artwork, not benchmark results.

## Qualification sequence
1. Local test result — 13/13 PASS.
2. Exact Git source readback — independently check committed source and specification.
3. GitHub Actions — run tests against exact commit SHA and report actual conclusion.
4. Pages — check deployment on exact commit separately from source/CI; hosted readback requires a distinct check.
5. Custody — require anchored original-source history, authorized issuer signing, cross-session highwater, independent witness acquisition and adversarial power-loss / corrupt-storage tests.
6. Only after these gates can broader production self-improvement or autonomous operation be evaluated.

## Next
SELF 038 — The Open Convergence: explicitly published read-only proof bundles and independently replayable qualification, with no unchecked self-issued credentials.

IDENTITY: UNCHANGED IN TOY MODEL
HISTORY: LINKED SQLITE RECEIPTS
CROSS-SESSION REPLAY: LOCALLY TESTED
REAL AUTHENTICATION: HOLD
EXTERNAL FINALITY: HOLD
