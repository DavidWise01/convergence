# SELF-BOUND-038 — The Distributed Convergence: Signed Portable Histories and Explicit Trust Anchors

Series: SELF 039 — The Distributed Convergence
Date: 2026-12-13
Status: EXECUTABLE PROTOTYPE; LOCAL TESTS PASS; EXTERNAL CUSTODY FINALITY HOLD

## Advancement
The new Python implementation in `research/brace/self_bound_038.py` adds Ed25519 signatures to a self-contained portable history. Verification accepts an issuer public key from a separately provisioned trusted key registry, a policy-defined set of trusted witness-domain public keys, a required distinct-domain count, and an optional external retained history-tip anchor. The verifier replays the full predecessor-linked chain and checks exact state transitions, nonce uniqueness and resource balance.

It is not sufficient to send public keys inside the same untrusted bundle and then claim authenticity: the registry and anchor are inputs from the verifying party and must be established via an authenticated channel outside the bundle. The example signs records with locally generated test keys and does not enroll any real institutional custodian.

## Observed local qualification
A 16-test local Python unittest run passed on December 13, 2026. The tests exercise valid signatures, JSON portability, matching/mismatching external tip, substituted/unknown issuer, tampered/rehashed source history, duplicate witness domains, forged/mismatched witness signature, untrusted/insufficient witnesses, nonce replay, altered predecessor and resource deficit.
Run: `python -m unittest research/brace/self_bound_038.py -v`.
Dependency: `cryptography>=43,<50` (tested locally with 46.0.4).

Local tests were run against the initial full working prototype; the committed version expresses the same test scenarios but exact-GitHub-source qualification requires the new CI workflow to run. Do not transfer the local PASS result automatically to the commit.

## Trust separation
The verifier distinguishes:
- Internal integrity: canonical SHA-256 receipt links and replayed transitions agree.
- Issuer authenticity: an Ed25519 signature verifies against an independently supplied enrolled public key.
- Witness-domain signature check: different configured domains signed the same manifest bytes.
- External retained-tip comparison: a separately supplied expected tip equals the reconstructed accepted tip.

A distinct domain label and valid signature **do not prove** independent collection, independent organizational control, durable custody, correct authorization epoch, revocation freshness, or historical truth. Those need separate evidence. Likewise, an externally provided anchor is only as trustworthy as its source. Authentication is not automatically finality.

## Known limits
- No real signed genesis/enrollment or revocation store.
- No trusted real-world witness acquisition methods or independent network fetches.
- No durable one-use challenge consumption across separately operated signers.
- No cross-domain consensus/Byzantine fault-tolerant checkpoint protocol.
- No power-loss injection, external immutable root archive or independent highwater recovery.
- The signed bundle remains a sample protocol, not operational custody.
- Source timestamps, real identity and actual resource units are not established.
- The art and all numerical status labels within it are conceptual, not observed benchmark results.

## Prospective next qualifications
1. Independently pin issuer enrollment and signed genesis commitment.
2. Independently retrieve two witness receipts and source acquisition logs; reject dependent mirrors despite distinct labels.
3. Bind signer and witness authority epochs, scopes, revocations, nonce consumption and retained highwater.
4. Test malicious complete-history substitution against an independently anchored original, not merely a user-supplied string.
5. Test crash recovery using durable transactions on separate storage and hosts.
6. Reproduce source and CI results against exact Git SHA and externally read back hosted Pages at that SHA.
7. Retain competing branches without choosing a new tip solely by timestamp or number of witnesses.

## Prior CI / publication
SELF-BOUND-037 run 49186887903 succeeded, while its exact-SHA Pages run 49186886445 was cancelled. Later unrelated Pages runs succeeded; this does not retroactively qualify that exact SHA. The latest default branch contained newer non-SELF work and was preserved before the new files were committed.

## Next
SELF 040 — The Witnessed Convergence: independently acquired source evidence and qualified signer-epoch succession, with explicit split-brain and replay rejection.

IDENTITY: UNCHANGED IN TEST MODEL
HISTORY: REPLAYED AND SIGNED IN TOY PROTOCOL
WITNESS DOMAIN SIGNATURES: TESTED
INDEPENDENT EVIDENCE ACQUISITION: HOLD
DURABLE CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
