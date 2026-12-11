# CONVERGENCE-039 — Authenticated Remote Publication Retrieval and Retained Evidence

## Transport contract

Unlike 038's supplied local snapshots, 039 performs **actual HTTP(S) GET** requests. Production retrieval requires an explicit HTTPS URL and an exact caller-supplied host allowlist, standard TLS certificate verification, a SHA-256 pin for the expected body, no HTTP redirects, a fixed 10-second timeout, and a 2 MiB response-size ceiling. Credentials in URLs, fragments, query strings, private-address HTTPS endpoints and unexpected HTTPS ports are rejected. Loopback HTTP is restricted to a dedicated, explicitly enabled test path.

Two *different remote resource URLs* must supply the exact same pinned bytes, byte-for-byte equal to the original authenticated Ed25519 witness receipt; 037 verifies its source, certificate, enrolled key, authority tip, checkpoint tip and nonce. Matching HTTP publications are evidence of remotely retrieved bytes. Even different hostnames or CDN locations alone do NOT prove separate administration, key control, or third-party witnessing.

The output includes the two exact retrieval URLs and their pinned content digests, separately retained in a SQLite WAL/FULL append-only hash commitment chain. Evidence readback validates record ancestry and compares with a separately supplied expected highwater. Repeated nonce and stale highwater are rejected.

## Test boundaries

18 tests exercise actual local HTTP server requests (not mocked fetch): valid content, two GETs, production HTTPS enforcement, host allowlist rejection, redirect refusal, HTTP 404 refusal, source body substitution, competing remote body, stale authority, mutated source, duplicate URL, persisted acceptance, restart replay, stale highwater, deleted history, corrupted evidence, unqualified verdict and certificate substitution.

A CI step also retrieves a **real, publicly hosted** file from raw.githubusercontent.com at the immutable checkout commit and verifies its SHA-256 against the matching tracked file. This verifies the HTTP retrieval path; it is NOT a real third-party signed source certificate or independent witness custody.

To test remote fetch with real immutable expected bytes:

```sh
python research/shadows039/remote039.py fetch HTTPS_URL EXPECTED_SHA256 ALLOWLIST_HOST OUTPUT_FILE
```

## Outstanding custody evidence

A genuinely independent witness still needs to enroll its own signing key, retain signed source receipts and nonce highwater, and expose an independently inspectable publication. No such separate governance is established here. The original HJC-125 six projectors and frozen HJC-132 archive remain unavailable, so their original common-kernel dimension remains HOLD. Physical power-loss and durable cross-machine agreement remain untested.

**Next CONVERGENCE-040:** remote publication highwater succession and pinned independent witness enrollment from a real separately administered source, with no promotion of finality on synthetic evidence.
