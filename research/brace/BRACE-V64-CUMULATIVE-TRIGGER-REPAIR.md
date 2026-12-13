# BRACE v64 — Historical Cumulative CI Trigger Repair, Batch 2

## Completed source changes
Ten GitHub Actions workflow files (v39–v48) had broad `research/brace/**` push triggers. They have been updated to explicit triggers enumerating the actual cumulative test files, historical implementation modules available through each version, associated report and the workflow file itself. Manual `workflow_dispatch` remains intact.

These workflows run cumulative tests from earlier versions, not merely their most recent test. Consequently, their explicit trigger lists are longer than those of v49–v63. The scope is intentionally conservative to avoid silently excluding predecessor test changes.

## Audit
`brace_ci_scope_v64.py` checks:
- all ten v39–v48 workflow files exist;
- a single manual dispatch and explicit push filter are present;
- there are no wildcard, duplicate, or directory-escaping triggers;
- historical test files referred to by job commands remain represented in the push trigger list;
- listed source file dependencies exist in the current checkout;
- run status, physical recovery and external custody are never inferred from a passing static scope audit.

`test_brace_ci_scope_v64.py` contains ten negative and positive regression cases. GitHub Actions Python 3.12/3.13 is the independent test-execution gate; results must be observed before asserting CI PASS.

## Limitations
This batch changes source YAML only. Already queued workflows remain queued unless GitHub actually changes their run state. Older v2–v38 workflow trigger definitions may still enqueue unrelated builds. Exact historical workflow job conclusions and Pages deployment results must be verified separately.

External custody: UNVERIFIED.
Physical cold recovery: UNVERIFIED.
External finality: HOLD.

## Next
BRACE v65: review v29–v38 historical workflows, retaining each cumulative test dependency. Once wildcard remediation is complete, reconcile existing CI runs and stop on failed tests rather than accumulating more qualification claims.

Hegemonic. Diodic. Temporal.
