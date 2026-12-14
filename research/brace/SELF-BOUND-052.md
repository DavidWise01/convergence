# SELF 053 — The Provenance Boundary
Protocol: SELF-BOUND-052
Date: 2026-12-14
Status: synthetic/offline qualification; external finality HOLD

## Trust model
The verifier receives original source bytes, a separately pinned genesis public key, a separately pinned SHA-256 digest of the canonical signed genesis envelope, signed root transitions, a retained challenge inventory, and an external expected anchor. It must not infer any of these authoritative pins from the same untrusted candidate material.

Genesis is signed by its pinned root and binds identity, protocol, initial epoch, tip, highwater, and SHA-256 of the original source bytes. Each proposed root succession binds predecessor tip, highwater, new root, epoch and one-use challenge. Old and new roots both sign the same canonical payload.

Qualification is observation-only: the verifier does not consume challenge tokens, mutate provided records, admit a successor to a real ledger or promote external custody claims. Signature verification uses Ed25519 through cryptography. JSON is canonicalized with sorted keys and compact separators.

## Refusal and hold
Reject wrong genesis digest/key, invalid signatures, source alteration, epoch rollback, incorrect predecessor tip/highwater, duplicate challenge, reused key, malformed records and missing challenge authorization. Return HOLD_ANCHOR rather than accepting a newly calculated state when the independently supplied anchor does not match.

## Local test boundary
18 unittest checks passed with ResourceWarning treated as an error. Keys and evidence are synthetic in-memory fixtures. This qualifies bounded protocol behavior only. The genesis public key and genesis envelope digest are supplied by the fixture, not a separately governed independent authority. Separate operator control, publication provenance, crash durability, independent source custody, and real-world finality are not established.

## Follow-on
SELF 054: external provenance evidence retention with signed root enrollment, durable conflict HOLD and independent source-operator authentication.

PAST: CONSERVED
PRESENT: QUALIFIED IN TEST FIXTURE
FUTURE: REGULATED
INDEPENDENT CUSTODY: HOLD
EXTERNAL FINALITY: HOLD
