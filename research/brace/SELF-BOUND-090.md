# SELF-BOUND-090 — Authenticated Syndrome Witness Evidence

SELF 091 · December 15, 2026

## Security boundary
Different observation-group labels alone do NOT demonstrate independent witnesses. This synthetic qualification introduces a trusted Ed25519 public-key registry with distinct key fingerprints, session-bound and source-bound signed eight-stabilizer observation batches, signed sequence numbers, and explicitly linked predecessor claims.

Each incoming batch must verify its protocol domain, source SHA-256 digest, session, sequence, signing key, group identity, five odd-count readouts, and signature BEFORE it contributes to syndrome consensus. Duplicate witness domains or group IDs yield HOLD_SHARED_PROVENANCE; stale sequence/predecessor yields HOLD_REPLAY_OR_STALE; an insufficient number of witnesses yields HOLD_MISSING_WITNESSES; uncertain readouts or disagreement yield HOLD_AMBIGUOUS or HOLD_CONFLICT; an unsupported Shor syndrome yields HOLD_UNKNOWN_SYNDROME.

The three keys used in these qualifications are all generated **locally by one test process**. This is signature verification and simulated separation of signing domains, not proven administrative or off-host independence, independent hardware readout, or physical quantum-state fidelity. Ed25519 attests the origin of a signed *claim*, not the truth of that claim. Tests intentionally demonstrate that three valid keys can sign the same false syndrome.

## Monotonic and append-only observation ledger
A qualified three-witness consensus increments only the internal observation sequence, never external historical custody highwater. Accepted and rejected authenticated evidence are added to a SHA-256-linked unsigned in-memory observation chain; later replays cannot qualify as fresh measurements. Supplied retained pins can detect chain growth but not independent external custody. The inherited Mandelbrot/Julia/Einstein–Rosen-inspired J-hook remains artistic topology only.

## Qualification
`python -W error::ResourceWarning -m unittest research/brace/self_bound_090.py -v`

32 cases cover cryptographic signatures, wrong signing key, altered source and session, shared signing identity, group duplication, replay, conflicting signed observations, ambiguous readouts, simulated Shor syndromes, anti-promotion and retained evidence tampering.

## Limitations
No real independent custody or physical quantum hardware, no signature key lifecycle/revocation, no validated public-key trust root, no persistence across power loss, and no external finality. The result provides *evidence eligible for further admission*, not automated finality.