# CONVERGENCE-071 — Immutable Publication Original and Cross-Session Receipt

This published original records the acceptance boundary for an HTTPS readback of a commit-pinned source artifact and the corresponding local retained receipt ledger.

## Source and custody separation
A GitHub commit-specific HTTPS retrieval establishes that the fetched report bytes match the bytes at the workflow's checkout commit. It does **not** establish independently administered witness signing keys or multiple external custody organizations.

The 071 local SQLite WAL/FULL receipt audit requires a caller-pinned witness checkpoint digest, exact original SHA-256, a successor ordinal, a one-use nonce, and the exact predecessor receipt digest. The client performs two reads of a pinned immutable URL before local admission.

## Qualification claims
The regression suite tests a synthetic fetch transport in-process. A separate CI step uses real HTTPS against raw.githubusercontent.com and compares the original bytes with this report in the same GitHub commit. It must be reported separately from synthetic witness tests.

## Explicit limitations
- HTTPS publication on GitHub is not independent issuer administration.
- Source SHA-256 and public readback do not substitute for Ed25519 original issuer signatures.
- A local SQLite journal is not external retention, nor demonstrated power-loss durability.
- Cross-session verification means process reopen against a caller-pinned retained tip; it does not imply independent external witness highwater.
- The current 071 receipt ledger checks an independently supplied 070 witness tip; it does not itself reverify the entire 067–070 chain. CI executes the 069 and 070 regression suites separately.

independent_custody=UNVERIFIED
external_finality=HOLD
deployment=HOLD

## Next natural bound — CONVERGENCE-072
Introduce real, separately administered witness-authenticated checkpoint originals with distinct out-of-band trust anchors and retained independent custody receipts, then cross-check exact source and predecessor continuity. Preserve HOLD without that evidence.
