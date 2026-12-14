# SELF-BOUND-065 — Julia Bifurcation Ledger

**Series:** SELF 066 — The Julia Bifurcation Ledger  
**Date:** 2026-12-14  
**Status:** local synthetic demonstration; independent external custody HOLD.

## Mathematical model

The Julia escape-time recurrence is z(n+1) = z(n)^2 + c, bounded to 512 iterations with finite numeric coordinates. Distinct numerical trajectories do not imply distinct historical identities.

## Authenticated observations

Each witness observation is Ed25519 signed over identity, domain, history tip, historical highwater, epoch, the SHA-256 digest of provided original bytes, Julia seed, and escape iteration. Signatures are verified against separately supplied domain-key pins. Repeated calculations never create a new witness identity.

## Retained SQLite ledger

The database preserves each valid signed observation in append order. SHA-256 chained receipts are recomputed and signatures are rechecked on audit and reopen. Claim disagreement between two domains produces HOLD_CONFLICT while retaining both signed statements. A missing second signer produces HOLD_MISSING_WITNESS. A separately supplied {count, tip} pin detects a truncated tail with HOLD_PIN_MISMATCH. The ledger performs no automatic custody promotion.

## Qualification

The deterministic suite in `research/brace/self_bound_065.py` contains 20 unittest cases, including valid histories with different Julia trajectories; conflicting tips and highwater; forged keys; forged signatures; altered original bytes; replay; SQLite reopening; truncated tails; and hash-chain mutation. Run with resource warnings treated as errors:

```sh
python -W error::ResourceWarning -m unittest research/brace/self_bound_065.py -v
```

## Explicit limitations

All signing keys, original bytes and trust-domain names are test fixtures controlled by one local actor. No remotely independent witness is actually enrolled, no crash or power-loss experiment is performed, and the separately retained pin is only a test input. SQLite records are not a substitute for physically independent custody. Successful CI and Pages are not external cryptographic finality.

**Identity:** preserved.  
**Historical conflicts:** retained.  
**Independent custody / external finality:** HOLD.
