# BRACE v67 — Historical Cumulative Trigger Repair, Batch 5

## Verified predecessor
BRACE v66 Actions run 49065024869 completed successfully, and its Pages deployment run 49065038267 completed successfully. These are hosted CI and GitHub Pages outcomes, not evidence of external physical custody.

## Changed workflow triggers
The ten BRACE workflows v9–v18 previously had a broad `research/brace/**` push trigger. Each now has a literal file-level push filter for the exact cumulative tests in its job command, matching original implementation modules, the version's report and the shared `brace-ledger.mjs`. The workflow's own YAML path and manual workflow dispatch are retained. The cumulative test commands themselves were not removed or rewritten.

v67's read-only trigger-scope checker rejects missing cumulative tests or modules, wildcard/escaping triggers, duplicate or nonliteral path entries, absent manual dispatch, foreign trigger paths and missing on-disk sources. Twelve regression tests accompany the checker; the test suite must execute in GitHub Actions before CI PASS can be stated.

## Remaining boundary
- v2–v8 and the original BRACE receipt workflow still require explicit trigger audit.
- Historical queued runs require separate status and job conclusion evidence.
- Explicit test and matching source triggers are not proof of complete transitive or dynamic module dependency closure.
- Independent custodian administration and authentic off-host retention: UNVERIFIED.
- Actual independently witnessed physical cold recovery: UNVERIFIED.
- External finality: HOLD.

## Next
BRACE v68: finish earliest-workflow trigger remediation (v2–v8 plus base receipt workflow), then inspect the historical Actions backlog and actual errors before further expanding artificial qualification levels.

**Hegemonic. Diodic. Temporal.**
