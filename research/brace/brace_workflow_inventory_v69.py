#!/usr/bin/env python3
"""BRACE v69: repository-wide, read-only Actions trigger and dependency inventory.

Only literal YAML push path entries are classified. No dependency closure, completed
CI, external custody, or physical recovery is asserted from this static audit.
"""
import json
import re
import sys
from pathlib import Path

WORKFLOW = re.compile(r"brace-v(\d+)\.yml$")
PATH = re.compile(r"^\s{6}- ['\"]([^'\"]+)['\"]$")
IMPORT = re.compile(r"(?:\bfrom\s*|\bimport\s*|\bimport\s*\(|\brequire\s*\()\s*['\"](\.[^'\"]+)['\"]")
NODE_TEST = re.compile(r"research/brace/([A-Za-z0-9_.-]+\.test\.mjs)")

def classify(text, strict=True):
    if not isinstance(text, str):
        raise ValueError("{{ why? [[ d i d (( u stop )) ]] }} invalid YAML text")
    lines = text.splitlines()
    paths = []
    in_paths = False
    for line in lines:
        if line == "    paths:":
            in_paths = True
            continue
        if in_paths:
            match = PATH.fullmatch(line)
            if match:
                paths.append(match.group(1))
                continue
            if strict and line.startswith("      ") and line.strip():
                raise ValueError("{{ why? [[ d i d (( u stop )) ]] }} nonliteral path entry")
            in_paths = False
    return paths

def audit(root):
    root = Path(root)
    wf_dir = root / ".github" / "workflows"
    brace_dir = root / "research" / "brace"
    if not wf_dir.is_dir() or not brace_dir.is_dir():
        raise ValueError("{{ why? [[ d i d (( u stop )) ]] }} repository folders unavailable")
    records = []
    for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        body = wf.read_text(encoding="utf-8")
        is_brace = wf.name == "brace-receipts.yml" or WORKFLOW.fullmatch(wf.name) is not None
        paths = classify(body, strict=is_brace)
        broad = sorted(p for p in paths if any(ch in p for ch in "*?["))
        missing = sorted(p for p in paths if
            not any(ch in p for ch in "*?[") and
            not (root / p).is_file() and not (root / p).is_dir())
        test_paths = sorted(set("research/brace/" + t for t in NODE_TEST.findall(body.split("\njobs:",1)[-1])))
        uncovered = sorted(p for p in test_paths if p not in paths) if is_brace else []
        files_covered = set(paths)
        unresolved_imports = []
        # Direct, static, relative imports of files named in the path trigger list.
        # This is not a full transitive or dynamic dependency closure proof.
        if is_brace:
            for p in sorted(files_covered):
                path = root / p
                if not (p.startswith("research/brace/") and p.endswith((".mjs", ".js")) and path.is_file()):
                    continue
                for ref in IMPORT.findall(path.read_text(encoding="utf-8")):
                    target = (path.parent / ref).resolve()
                    try:
                        relative = target.relative_to(root.resolve()).as_posix()
                    except ValueError:
                        unresolved_imports.append({"source":p,"import":ref,"reason":"outside repository"})
                        continue
                    if not target.is_file() or relative not in files_covered:
                        unresolved_imports.append({"source":p,"import":ref,"target":relative})
        records.append({"workflow":wf.name,"brace":is_brace,
            "pathCount":len(paths),"broadPaths":broad,"missingPaths":missing,
            "uncoveredTests":uncovered,"uncoveredDirectImports":unresolved_imports[:40],
            "directImportCountTruncated":len(unresolved_imports)>40,
            "manualDispatch":"  workflow_dispatch:" in body})
    brace = [r for r in records if r["brace"]]
    other = [r for r in records if not r["brace"]]
    faults = [r["workflow"] for r in brace if
        r["broadPaths"] or r["uncoveredTests"] or not r["manualDispatch"]]
    issues = [r["workflow"] for r in brace if r["missingPaths"] or
              r["uncoveredDirectImports"] or r["directImportCountTruncated"]]
    return {"status":"STOP_BRACE_TRIGGER_ERROR" if faults else
            "HOLD_DEPENDENCY_REVIEW" if issues else "TRIGGER_INVENTORY_SCREENED_FINALITY_HOLD",
        "workflowCount":len(records),"braceWorkflows":len(brace),
        "nonBraceWorkflows":len(other),
        "braceTriggerFaults":faults,"braceDependencyReview":issues,
        "nonBraceBroadWorkflowNames":[r["workflow"] for r in other if r["broadPaths"]],
        "records":records,"CIExecuted":False,"pagesDeploymentVerified":False,
        "transitiveDependencyClosureProven":False,"externalFinality":"HOLD"}

if __name__ == "__main__":
    try:
        if len(sys.argv)!=2:
            raise ValueError("usage: python brace_workflow_inventory_v69.py repo-root")
        result=audit(sys.argv[1])
        print(json.dumps(result, sort_keys=True, separators=(",",":")))
        if result["braceTriggerFaults"]:
            sys.exit(1)
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
