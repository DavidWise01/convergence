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

## Next
Resolve any actual v71 CI error first. Then a separate dynamic-import/independent provenance qualification can be designed using pinned external evidence rather than synthetic fixture success.

**Hegemonic. Diodic. Temporal.**
