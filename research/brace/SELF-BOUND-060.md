# SELF-BOUND-060 — Julia Divergence Witness

**Artwork:** SELF 061, Julia Divergence Witness (2026-12-14).

## Hypothesis

Repeated or divergent numerical trajectories do not confer historical signing authority. Two
independently *pinned test keys* signing matching source digests and historical anchors may
produce different Julia escape trajectories without a historical fork. Conflicting signed
highwater, tip, epoch or identity must be retained as `HOLD_CONFLICT`.

## Protocol

- The Julia recurrence is `z_(n+1) = z_n^2 + c`, with bounded 1–512 iterations, finite complex
  inputs and deterministic trajectory fingerprints. The artwork visualizes this recurrence
  for `c=-0.74543+0.11301i`.
- Each synthetically enrolled signing key signs a canonical record containing domain,
  source digest, identity, tip, highwater, epoch, Julia parameters, and trajectory digest.
- Independently supplied public-key pins and original source bytes are required verifier
  inputs. All observations are authenticated before adjudication.
- Duplicate domains and invalid signatures are rejected. Missing distinct pinned domains
  produces `HOLD_MISSING_WITNESS`.
- Divergent authenticated histories produce `HOLD_CONFLICT`, with both statements returned.
  Matching histories but mismatched externally supplied anchor produce `HOLD_ANCHOR`.
- Distinct numerical trajectories, with matching authenticated histories, produce
  `MATCH_AUTHENTICATED_HISTORY`, explicitly not external finality.

## Scope and evidence

Run `python -W error::ResourceWarning -m unittest research/brace/self_bound_060.py -v`
from the repository root after installing `cryptography>=43,<50`.
The local prototype passed 20/20 tests before publication. CI qualifies the published
source separately. Tests exercise deterministic Julia iteration, non-finite/oversized
parameters, signed tampering, forged and substituted keys, source changes, duplicate
domains, absent domains, two conflicting signed histories, stale external anchors and
nonmutation of inputs.

All keys, evidence and witnesses originate from a single synthetic test environment.
No independently controlled operators, live original-source acquisition, crash-safe
persistent record store, or physical custody finality has been demonstrated.

**INDEPENDENT CUSTODY: HOLD · EXTERNAL FINALITY: HOLD.**
