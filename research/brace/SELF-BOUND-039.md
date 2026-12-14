# SELF-BOUND-039 — The Witnessed Convergence: Custodian Succession and Witness Receipts

Series: SELF 040 — The Witnessed Convergence
Date: 2026-12-13
Status: EXECUTABLE PROTOTYPE; REAL INDEPENDENT WITNESS ACQUISITION AND CUSTODY HOLD.

## Purpose
Extend SELF-BOUND-038's signed portable history with a cross-signed successor authority declaration, pinned predecessor and retained highwater, one-use challenge, and separately enrolled witness-domain signatures. Preserve distinct concepts: signature correctness, authorization, independent observation, and durable succession.

## Executable artifact
`research/brace/self_bound_039.py` implements:
- `issue_successor`: old issuer and new issuer sign the identical domain-separated payload naming parent tip, highwater, authority epoch, successor public key and one-use challenge.
- `verify_succession`: checks required keys, pinned predecessor, highwater, expected epoch, unconsumed challenge membership and both Ed25519 signatures against separately supplied enrolled old key and proposed new key.
- `witness_receipt` and `verify_witnesses`: signed original source digest and tip with domain, key and claimed acquisition label; accepts only registered keys, distinct domain labels and distinct nonempty acquisition labels. These are checks of supplied claims, not proof of independent data collection.
- Sixteen reproducible unittest cases test signed succession, old/new key substitution, replay, epoch/highwater/stale tip mismatches, forged witness signatures, duplicate domain, reused acquisition label, unknown domain, insufficient witness count, wrong source and portable serialization.

Run: `python -m unittest research/brace/self_bound_039.py -v`.
Dependency: `cryptography>=43,<50`.

## Observed local tests
Sixteen Python tests passed locally before committing code. They were run against the initial full working prototype. Exact SHA qualification requires the linked GitHub Actions workflow to finish separately.

## Critical limits
- The issuer's enrollment registry, trusted predecessor tip, available challenge set, and witness public-key registry are all externally supplied *inputs*; the prototype does not implement durable, independently anchored enrollment, highwater or challenge consumption.
- The successor is returned as a qualified *proposal*; the code does not atomically mutate custody state or install authorized roles.
- Distinct witness signatures and different acquisition labels do not establish independent collection or control of separate organizations. A dishonest source can label duplicate observations differently.
- Signatures over a digest do not establish truth of measurements, signer authorization beyond the provided registry, independent external publication, or cryptographic finality.
- No live network acquisition, timestamp freshness, revocation policy, crash/power-loss test, fork resolution or cross-host quorum is implemented.
- Image art is conceptual. Do not rely on any numbers or qualification labels embedded in the JPG.

## Required next tests
1. Enroll issuer authority under independently pinned, signed genesis with valid revocation epochs.
2. Atomically consume challenge and commit successor in durable storage; inject failures and recover exact highwater.
3. Retrieve source evidence independently from two genuinely separately controlled witnesses; record acquisition mechanisms rather than self-declared labels.
4. Preserve conflicting signed successors from the same predecessor and HOLD finality until authorized resolution.
5. Authenticate source and hosted readback to an exact SHA and independently retained immutable anchor.
6. Run controlled partition, rollback, mirror-laundering and cross-session replay tests.

## Predecessor publication
SELF-BOUND-038 CI run 49190847456 and exact-SHA Pages workflow 49190845136 both completed SUCCESS for commit 8b3031f8449c7cbf9ba13b826f701b6b7452b4f1. Newer unrelated commits were preserved on main.

## Next
SELF 041 — The Independently Witnessed Self: source-acquisition attestation, externally pinned historical highwater and robust conflicting-succession holds.

IDENTITY: UNCHANGED IN PROTOTYPE
HISTORY: PINNED BY INPUT
DOUBLE SIGNATURES: LOCALLY TESTED
ACTUAL WITNESS INDEPENDENCE: HOLD
DURABLE SUCCESSION / EXTERNAL FINALITY: HOLD
