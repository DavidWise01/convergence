# BRACE v71 — Repository Reconciliation and Runtime Path Screening

## Verified predecessor
The BRACE v70 qualification run 49119377516 completed SUCCESS, including its Python 3.12 and 3.13 static relative-import closure jobs. The repaired BRACE v63 compatibility run 49119352567 also completed SUCCESS. GitHub Pages run 49119410006 completed SUCCESS and deployed the v70 source report.

## v71 qualification design
The verifier `brace_runtime_screen_v71.py` combines:
1. The current repository-wide Actions inventory from BRACE v69, checking that no BRACE broad-trigger faults have reappeared.
2. The four-workflow static import closure verifier from v70 (v52, v54, v60 and v61).
3. A conservative dynamic JavaScript `import(variable)` or `require(variable)` screen.
4. Source-level inspection of Python subprocess scripts referenced by the supported `const SCRIPT=join(dirname(fileURLToPath(import.meta.url)), "...py")` pattern. This requires the file to exist, be an explicit workflow trigger and have parsable Python syntax.

The module scanner does not evaluate expressions, discover arbitrary runtime module names, establish all Python import chains, or invoke real off-host evidence. Such claims remain unverified. The tool emits a structured HOLD when unresolved dynamic import candidates occur.

Eight adversarial regression cases check the scope, missing path, missing subprocess file, invalid Python, dynamic import candidates and repository trigger faults. GitHub Actions will execute these tests on Python 3.12 and Python 3.13 and run the real checkout audit.

## Classification rules
- Source audit run completed SUCCESS: software screening only.
- Completed failed job: STOP and repair before promoting any dependent qualification.
- Cancelled/queued/pending Actions or Pages: not a successful publication.
- Independent off-host custody: UNVERIFIED.
- Physical power-loss recovery: UNVERIFIED.
- External finality: HOLD.

## Observed first-run error and repair (December 13, 2026)

The initial v71 run **49120607640 FAILED** after all eight adversarial fixture tests passed. Its real-checkout audit found the previously unlisted Python subprocess dependency `research/brace/sqlite_cas_v15.py`, reached through `brace-sqlite-v15.mjs`, which is imported transitively by v52 and v54.

The source file existed. Its omission was a workflow-trigger dependency, not proof of missing physical custody. Explicit source triggers were added to v52 (commit `bfe7322d4b2416c1cbbdb308b58bfa640b563478`) and v54 (commit `ad4a3a97aa713396299200100452bb20b959dbe4`). Their individual GitHub Actions runs **49120653886** and **49120657790** completed SUCCESS. The older v63 exact-path manifest was reconciled in commit `0588ecc2da2c00422941a8259352699b86dd87e2`; run **49120667492** completed SUCCESS on Python 3.12 and 3.13.

The v71 workflow itself now monitors these corrected workflow files and both known Python subprocess scripts. Its replacement run needs independent completion/readback before v71 may be marked SUCCESS. The original failed run is retained as immutable diagnostic history.

## Corrected v71 hosted qualification — PASS

GitHub Actions run [49120686028](https://github.com/DavidWise01/convergence/actions/runs/49120686028) completed **SUCCESS**: Python 3.12, Python 3.13 and immutable source double-read all passed. The Python 3.12 job log reports:

- 127 current workflow definitions; 71 BRACE workflows.
- Zero BRACE trigger faults.
- 48 unrelated non-BRACE workflows with broad path patterns, retained for independent project-specific review.
- v52: 15 static source modules; detected triggers for both `sqlite_durable_v51.py` and `sqlite_cas_v15.py`.
- v54: 15 static source modules; detected trigger for `sqlite_cas_v15.py`.
- v60 and v61: three static source modules each.
- No nonliteral dynamic-import candidates within these four audited path inventories.
- `dynamicResolutionProven: false`, `fullPythonImportClosureProven: false`, `externalFinality: HOLD`.

The earlier failed run [49120607640](https://github.com/DavidWise01/convergence/actions/runs/49120607640) is preserved. The static and subprocess trigger regression was repaired before the successful qualification.

## Next
Resolve any actual v71 CI error first. Then a separate dynamic-import/independent provenance qualification can be designed using pinned external evidence rather than synthetic fixture success.

**Hegemonic. Diodic. Temporal.**
