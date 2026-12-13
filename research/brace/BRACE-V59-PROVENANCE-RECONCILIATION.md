# BRACE v59 — Dual Provenance Pin Reconciliation

v59 checks two allegedly independent SHA-256 pin ledgers against immutable digest pins held outside both candidate ledgers. It refuses byte changes, source disagreement, wrong highwater, stale ceremony challenges, wrong epoch, and duplicate claimed operators. If both ledgers agree, it invokes v58 to verify 14 local original files against the pinned SHA-256 values.

This is a strict **integrity and equivocation screen**. It does NOT establish that the external pin source operators are independent, that the authority roots are trustworthy, or that a physical cold restart occurred. Supplying both manifests from one administrator is still possible and cannot be detected by this source-level checker.

## Operational requirements
1. Actual consenting independent custodians and auditors must enroll with trustworthy out-of-band identity verification.
2. Independently preserve both provenance pin ledgers and a third-party trusted SHA-256 commitment to each, before the ceremony.
3. Use a fresh challenge and keep the original highwater under control of the auditor, not the candidate custodian.
4. Obtain authentic off-host originals, externally witnessed power cycling, process-restart readback and durable challenge replay rejection.
5. Submit both ledgers and the independently retained anchor to `python research/brace/brace_provenance_v59.py candidate.json pins-a.json pins-b.json anchor.json`.
6. Treat a successful script exit as agreement of submitted records, not actual external finality.

## Status
Implementation and 15 regression tests committed. GitHub CI and Pages hosted deployment must be checked separately.
Independent administrator control: UNVERIFIED.
Physical cold recovery: UNVERIFIED.
External finality: HOLD.

**Hegemonic. Diodic. Temporal.**
