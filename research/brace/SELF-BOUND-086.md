# SELF-BOUND-086 — Logical Memory Under Seeded Stochastic Noise

SELF 087 · December 15, 2026

## Scope
Extends the nine-qubit Shor-code exact statevector simulator (512 complex amplitudes) with **independent per-qubit Pauli faults**. For each of 9 qubits, a seeded pseudo-random Bernoulli trial causes a fault with probability p, then X, Y, or Z is chosen uniformly. Each Monte Carlo trial starts from the *same original logical encoded state*, not the preceding trial's recovered state. Therefore this is a **single-round independent-trial noise census**, not a physical long-lived memory lifetime experiment.

An exact single-Pauli error is corrected by the Shor code, while fault weights >=2 are always categorized HOLD_MULTI_FAULT, irrespective of coincidental repair success. The empirical statistic called baseline_encoded_infidelity_rate is the fraction of noisy physical codewords whose *full encoded-state overlap* has dropped below one; it must NOT be interpreted as an unencoded logical-qubit failure rate, a fair logical-decoder benchmark, or evidence of quantum advantage.

The exact probability of zero or one physical faults is P(W≤1)=(1-p)^9+9p(1-p)^8. For this ideal one-error recovery guarantee, qualified_failure_count=0 by construction and verification; no claim about the arbitrary multi-error tail is made. Multi-error outcomes can have unrecognized syndromes and are held, not promoted.

## Temporal evidence
A SHA-256 predecessor-linked in-memory record preserves each fault set, Pauli weight, syndrome/correction, encoded-state overlap before and after recovery, logical trial index, and terminal census summary. It is append-only within the running object and refuses altered retained receipts. A supplied historical pin can detect growth/truncation of the visible ledger. Results remain unsigned and locally held: not independent custody or cold recovery.

The inherited Mandelbrot → Julia → ER_TUNNEL → J_HOOK → ORIGIN_0 → Mandelbrot path is conceptual geometry. The chronological receipt sequence is never reset by a J-hook traversal.

## Reproduce
`python -W error::ResourceWarning -m unittest research/brace/self_bound_086.py -v`

74 tests: 50 inherited exact Shor/repeated logical-memory cases plus 24 stochastic fault injection, analytic probability, empirical calibration, repeated seeds, multi-error refusal, receipt and authority integrity cases.

## Limits
No experimental qubits, full arbitrary-noise correction, realistic circuit or syndrome measurement noise, fault-tolerant threshold inference, external independent custody, or external finality.