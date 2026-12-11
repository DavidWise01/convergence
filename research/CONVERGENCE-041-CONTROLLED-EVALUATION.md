# CONVERGENCE-041 — Bounded Candidate Evaluation and Signed Plan Approval

## Objective

Qualify proposed improvements without performing self-modification. CONVERGENCE-041 extends the immutable 040 brace/box/toroid accepted-plan receipt into a deterministic, testable evaluation chamber. Candidate and baseline behavior are read only from bounded, SHA-256-pinned canonical JSON lookup fixtures. No arbitrary candidate program, shell command, model weights, prompt, agent capability, or deployment action is evaluated or rewritten.

## Evidence protocol

An accepted CONVERGENCE-040 proposal must preserve its exact original receipt digest, baseline SHA, candidate SHA and three affirmative gates. The same exact source bytes must match their separately supplied pins at evaluation. Any changed candidate digest or in-memory receipt is refused, even if a new candidate file has a valid SHA.

Each pinned test case carries an exact input, expected integer output and a criticality flag. A baseline and candidate are evaluated on the same cases. A qualified candidate must pass every critical test with no critical regression and reach an explicitly bounded minimum gain across noncritical tests. All per-test results, including unsuccessful candidate results and observed regressions, are recorded in a canonical SHA-256-bound evidence report.

A SQLite WAL/FULL ledger retains both accepted and unsuccessful evaluations as append-only hash commitments. Its predecessor is validated against a caller-retained expected highwater to reject rollback and conflicting branches.

## Approval boundary

A separate operator public-key SHA-256 must be pinned before a signed review approval can be consumed. The signed, domain-separated authorization binds the exact evaluation digest, proposal identity, baseline/candidate digests, and a one-use challenge. Signature verification uses Ed25519. Neither a passing test nor an operator signature authorizes live software replacement: the only permission granted is **PLAN_REVIEW_ONLY**, with execute=false and deployment=HOLD. The operator signer in the test suite is ephemeral and locally controlled, not an independently governed custodian.

## Regression suite

26 controls cover exact candidate gain, immutable source, critical regressions, absent critical cases, zero gain, changed pins, duplicate tests, malformed test suite, no code execution, retained passing and failing evaluations, replay/rollback/tampering, invalid signatures and signer enrollment, premature approval, rejected candidate approval, signed approval retention, duplicate approval, substituted evidence, baseline drift, noncanonical test files, and finite test ceilings.

## Qualification

With cryptography installed, run:

```sh
PYTHONPATH=research/recursive040:research/recursive041 python -m unittest discover -s research/recursive041 -p 'test_*.py' -v
```

No independent custody has been established. Historical HJC-125 source reconstruction is still HOLD. Real execution performance, operational safety, deployment/rollback, and beneficial self-improvement are UNTESTED.

**Next CONVERGENCE-042:** read-only sandbox differential replay with explicit human-approved execution policy, stable reproducibility across processes, and immutable rejection receipts—without granting autonomous deployment rights.
