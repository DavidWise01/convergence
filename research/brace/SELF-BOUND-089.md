# SELF-BOUND-089 — Correlated Syndrome Evidence and Refusal

SELF 090 · December 15, 2026

## Mathematical and historical boundary
A single nine-qubit Shor logical state is retained across qualified rounds. Each stabilizer produces an eight-sign syndrome. The synthetic readout model introduces two sources of classical bit flips: a **common-mode eight-bit mask** shared by every readout within a batch, and independent per-reading bit-flips. A fixed common-mode inversion can make repeated measurements unanimously wrong, so agreement between readings in one batch **does not demonstrate independent evidence**.

Each batch has an explicit synthetic group ID and separate random seed. Five within-group readings are majority-voted with a margin requirement, then at least three distinct odd-numbered batches must pass a second vote. Repeated group IDs yield HOLD_SHARED_GROUP; insufficient groups yield HOLD_MISSING_GROUPS; unreliable group decisions yield HOLD_GROUP_AMBIGUOUS; weak cross-group agreement yields HOLD_CROSS_GROUP; unrecognized aggregate syndromes yield HOLD_UNKNOWN_SYNDROME.

Group identifiers and pseudo-random seeds are **simulation metadata only**, not authenticated independent custody or proof of independent physical measurement devices. Common-mode faults across different groups or adversarial metadata can still defeat voting. A post-recovery fidelity check uses a known reference vector unavailable for general unknown quantum hardware.

## Correction and state preservation
Zero or one physical X/Y/Z error may be corrected if the evidence is admitted. More than one error yields HOLD_MULTI_FAULT. After a qualified correction, the J-hook completes MANDELBROT → JULIA → ER_TUNNEL → J_HOOK → ORIGIN_0 → MANDELBROT, retaining every raw batch, vote, correction or HOLD event in an unsigned SHA-256 chain. The original is not reset by a completed loop. No computation or agreement may promote custody highwater.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_089.py -v`

32 synthetic tests cover shared-mask correlated votes, group identity refusal, faulty/common-mode observations, all 27 individual Shor fault types, continuous rounds, chain tamper, pin mismatch and no authority promotion.

## Limits
Classical simulator with a simple common-mode readout model, not realistic ancilla extraction, physical error correlation testing, quantum hardware or external custody. The Einstein–Rosen tunnel is a conceptual graph edge. External finality HOLD.