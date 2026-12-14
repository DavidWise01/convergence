# SELF-BOUND-058 — Jacobi Conservation Witness

SELF 059 · December 14, 2026

## Purpose
Test whether two enrolled, separately keyed synthetic witnesses can report the same historical identity, source digest, highwater, and epoch under different orthogonal coordinate frames without equating numerical proximity with authority.

## Math and verification
Use a real symmetric 2×2 matrix A and a Jacobi rotation R. The rotation obeys R^T R = I and det(R)=+1, with R^T A R diagonal up to roundoff. Each witness signs its frame R, coordinates R*x, source digest, identity, tip, highwater, and epoch.

After Ed25519 signature verification, reconstruct canonical coordinates as R^T*(R*x) and check against a separately supplied world vector. Then separately compare the signed historical fields. Conflicting signed histories produce HOLD_CONFLICT with all claims preserved; equal signed histories inconsistent with the supplied anchor produce HOLD_ANCHOR.

## Tests and security boundary
The Python source contains 18 deterministic local unittest scenarios. Tested locally with resource warnings treated as errors; the first attempted test fixture failed on trying to sign nonfinite JSON, and was corrected to inject malformed input directly. Final local run: 18/18 PASS.

Pins and source bytes come from the same test process. Real independent organizational custody, independently authenticated genesis, physical durability and external finality remain HOLD. This is not a real quantum measurement or Hilbert-space authority claim.

## Reproduce
Install cryptography>=43,<50 then:
```
python -W error::ResourceWarning -m unittest research/brace/self_bound_058.py -v
```

Source: research/brace/self_bound_058.py
