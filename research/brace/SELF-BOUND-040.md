# SELF-BOUND-040 — The Independently Witnessed Self: Pinned Acquisition Claims and Conflict-Safe Succession

Series: SELF 041 — The Independently Witnessed Self
Date: 2026-12-13
Status: EXECUTABLE TEST MODEL; INDEPENDENT LIVE ACQUISITION AND CUSTODY FINALITY HOLD

## Implementation
`research/brace/self_bound_040.py` checks signed acquisition receipts against independently supplied endpoint pins, separately provisioned witness keys, a source-byte digest and retained original history tip/highwater. A successor proposal must be dual-signed by predecessor and successor keys and name the exact prior tip, epoch and highwater, as well as an unused challenge. Reused challenge identifiers are rejected within the supplied candidate set. Two simultaneously qualifying successor proposals trigger HOLD instead of selecting one by order or timestamp.

The default test policy requires at least two distinct witness domain names and differently pinned endpoints. Endpoint names and acquisition receipts are *claims* supplied to the verifier; no actual fetching from independent servers is performed. A signer can lie about source acquisition. This stage therefore cannot establish real-world independent acquisition.

## Observed local tests
A full 16-case Python prototype was executed locally, including successful proposed succession, roundtrip serialization, insufficient witness HOLD, missing successor HOLD, unknown domain, wrong endpoint, duplicate domain, wrong source, replaced witness key, modified acquisition, stale tip, wrong epoch, unconsumed-challenge requirement, forged successor signature, competing successors HOLD, and repeated challenge rejection. The GitHub version implements these same 16 scenarios but must be qualified separately by exact-SHA CI.

Run: `python -m unittest research/brace/self_bound_040.py -v`.
Dependency: `cryptography>=43,<50`.

## Unqualified boundaries
- No actual independently executed source requests, transport attestation, independent organizational ownership or separate witness storage.
- No true durable nonce consumption, authorized issuer enrollment/revocation, installed successor handoff, or cross-host atomic transactions.
- External source digest, highwater, keys, endpoint pins, challenge set and authority epoch are trusted *inputs* supplied by the verifier. Their independent establishment is outside this prototype.
- Two signed witnesses are not proof of independent observation if their data originates from the same controlling party.
- Both local and CI tests use synthetic keys and records; no historical public finality is demonstrated.
- The accompanying artwork is illustrative, not a real operational dashboard.

## Additional steps required for custody qualification
1. Establish read-only independently pinned original-ledger source bytes and immutable highwater at a separate trust domain.
2. Acquire and retain actual source observations through independently authenticated channels. Test duplicate data, endpoint aliasing and mirror laundering.
3. Use historical signed issuer enrollment, bounded authority scopes and revocation epochs.
4. Make challenge consumption and successor tip transition crash-atomic on disk, with no accepted split-brain.
5. Conduct separate-host adversarial tests for replay, power loss, truncated source, conflicting successor proposals and competing authenticated anchors.
6. Check Git source readback, exact-SHA CI, exact-SHA Pages deployment and independent hosted publication separately; never transfer qualification across SHA revisions.

## Previous run
SELF-BOUND-039 CI run 49192416381 succeeded, but exact-SHA Pages run 49192414045 was cancelled; do not claim that SHA's Pages success. Later separate Pages runs succeeded for different commits.

## Next
SELF 042 — The Conserved Witness: persistent highwater readback from separate trust domains, real source acquisition, and resource-bounded durable replay testing.

IDENTITY: HELD CONSTANT IN TEST MODEL
HISTORY: PINNED FROM VERIFIER INPUT
COMPETING SUCCESSORS: HOLD
LOCAL TESTS: 16 PASS ON REFERENCE PROTOTYPE
GITHUB CI: CHECK EXACT REVISION
REAL INDEPENDENT ACQUISITION: HOLD
EXTERNAL FINALITY: HOLD
