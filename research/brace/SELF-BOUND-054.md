# SELF-BOUND-054 — The External Highwater Witness
Series: SELF 055
Date: 2026-12-14
Status: LOCALLY QUALIFIED; EXTERNAL CUSTODY HOLD

## Purpose
Compare a rederived SQLite history against two separately pinned, Ed25519-signed highwater claims. Refuse rollback, unwitnessed advances and same-height forks. Preserve both authenticated competing witness statements under HOLD_CONFLICT, without choosing a winner.

## Trust and recovery
- The genesis digest is supplied separately to `reconcile`; no self-sourcing of root authority is accepted.
- Each configured witness has a distinct identifier and public key. This is **not** proof of separately controlled operators: fixtures use two keys in one local testing process.
- Signed claims bind protocol, witness identity, genesis, sequence and history tip.
- Local SQLite history is rehashed from genesis on every verification, using SHA-256 and canonical JSON.
- The read-only reconciliation decision never inserts, updates or deletes accepted history.
- MATCHED_HIGHWATER is a statement of byte/cryptographic consistency against provided pins, not independent third-party finality.

## Denial cases
HOLD_ROLLBACK: local retained sequence below signed highwater.
HOLD_UNWITNESSED: local sequence ahead of signed highwater.
HOLD_FORK: same sequence but different chain tip.
HOLD_CONFLICT: different valid witness claims; retain all checked claims.
REJECT: tampering, invalid signature, missing or duplicated witness key, invalid genesis, broken chain.

## Evidence
Local `python -W error::ResourceWarning -m unittest self_bound_054.py -v`: **18/18 tests passed** after correcting connection-cleanup warnings. Exact GitHub CI qualification must be checked separately.

## Nonclaims
Synthetic test keys, local storage, no independent enrollment, no live independently operated witness-domain fetch, no proof of physical power-loss durability, no third-party custody or finality.

Next: SELF 056 — The Witness Succession Highwater; preserve the signed predecessor and successor highwater across a durable signer rotation.
