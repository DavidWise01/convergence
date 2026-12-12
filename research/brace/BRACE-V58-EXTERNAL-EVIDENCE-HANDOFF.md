# BRACE v58 — External Custodian Evidence Acquisition Handoff

## Purpose
v58 replaces another simulated witness-attestation round with a concrete, offline, read-only evidence intake utility for **real and consenting external custodians**. The utility cannot enroll custodians automatically and must not treat submitted files as independent physical evidence merely because their SHA-256 hashes match.

## Files
- `brace_evidence_intake_v58.py`: reads candidate and **separately supplied** independent-pin manifests, checks exact canonical JSON, registry and consumption highwater, challenge, epoch, two claimed operators, and 14 required evidence-original files.
- `test_brace_evidence_intake_v58.py`: 15 unit tests covering valid candidate-byte screening, altered/missing/empty files, mispinned SHA, overlapping custody claims, stale pins, duplicate artifacts, invalid field/domain and noncanonical data.
- `.github/workflows/brace-v58.yml`: Python 3.12/3.13 qualification plus immutable public source readback.

## Evidence collection protocol (requires actual human cooperation)
1. Obtain informed participation and separately verified enrollment from **two genuinely independent administrators** and independent observing witnesses. Do not publish secret keys, personal identifying records, privileged access details or private original content.
2. Independently retain canonical trusted registry and consumption highwater, a fresh ceremony nonce and an epoch **before** receiving applicant-generated materials.
3. For each administrator, gather nonsecret redacted originals for `identity`, `authority`, `retention`, `power_cycle`, `restore`, `replay_rejection`, `witness`. Have an independent auditor record their bytes' SHA-256 in the second pin manifest.
4. Check exact bytes with `python research/brace/brace_evidence_intake_v58.py candidate.json independent-pins.json` from the isolated verification environment. Both JSON files must be canonical (sorted keys, compact separators, no trailing newline).
5. Independently evaluate signature provenance, operator independence, real storage control, actual witnessed power-loss evidence and durable one-use replay rejection. **v58 does not perform these real-world checks.**
6. Keep `externalFinality=HOLD` unless separate trustworthy evidence positively qualifies every required boundary.

## Distinction
`14/14 file hashes match` establishes only that 14 presented local files agree with the provided digest pins. It is **not** proof that those pins were retained independently, any administrator is independent, the witness observed a device restart, or the original receipts are truthful.

Current real custodian enrollment: NOT PERFORMED.
Real source artifacts enrolled: NONE.
Independent physical recovery: UNVERIFIED.
External finality: HOLD.

**Hegemonic. Diodic. Temporal.**
