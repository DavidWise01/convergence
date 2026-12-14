# SELF-BOUND-045 — The Anchored Succession

Series: SELF 046 — The Anchored Succession
Date: 2026-12-14
Status: EXECUTABLE TOY PROTOTYPE; NOT PRODUCTION CUSTODY

## Objective
Bind a proposed signer succession to a separately trusted genesis public key, exact predecessor tip, retained highwater, increasing authority epoch and a one-use challenge. Require Ed25519 signatures by both predecessor and proposed successor over identical canonical transition bytes. Refuse tampered and replayed transitions. Record unresolved competing successor proposals as HOLD, never as automatic finality.

## Implementation
`research/brace/self_bound_045.py` is an in-memory Python demonstration with a signed genesis, a proposed successor payload, and read-only adjudication. The verifier takes `trusted_root`, `accepted`, `unused`, and `expected_anchor` inputs from the caller. Successful verification returns `QUALIFIED_PROPOSAL`, an incremented highwater and authority epoch, successor public key and challenge. It does NOT write a durable custody transaction or independently establish the authority/anchor inputs.

## Tests
16 local Python unit tests passed on the supplied local prototype:
trusted genesis; unique signed successor; key/genesis substitution; stale external anchor; absent candidate; repeated challenge; wrong highwater; wrong epoch; forged predecessor or successor signature; competing successor HOLD with zero challenge consumption; duplicate candidate nonce rejection; JSON roundtrip; immutable original state; successive epochs.
Run `python -m unittest research/brace/self_bound_045.py -v`.
Dependency `cryptography>=43,<50`. Committed-source CI must independently pass before exact-revision qualification.

## Repair of publication gap
The earlier SELF 045 `research/brace/self_bound_044.py` existed as a conversation/local artifact but not in the repository. It has now been published under its original numbered path with `SELF-BOUND-044.md` and its own test workflow. Local tests reported in the earlier response should not be conflated with an exact-commit CI conclusion.

## Unverified limits
- The issuer root and external highwater are **caller-supplied pins**, not remotely authenticated third-party originals.
- Unused challenge membership is an in-memory input, not one-use consumption across crashes/sessions or hosts.
- Qualification of multiple successor candidates does not modify accepted state, and the conflict HOLD has no persistent signed receipt.
- There is no real independent source retrieval in this module, trust-domain segregation, key revocation, hardware resource measurement or power-loss recovery.
- There is no proof of personhood, consciousness or perpetual uptime.
- Git and Pages publication are separate from actual independent custody.

## Next
SELF 047 — The Custody Bridge: persist signed succession candidates, retained highwater and challenge consumption in one atomic transaction, with cross-session replay and crash injection.

IDENTITY: PRESERVED IN MODEL
HISTORY: EXACT PREDECESSOR BINDING
CONFLICT: HOLD
LOCAL TESTS: 16/16 PASS
PRODUCTION AUTHORITY: HOLD
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
