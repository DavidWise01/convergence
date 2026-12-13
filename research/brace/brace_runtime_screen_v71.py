#!/usr/bin/env python3
"""BRACE v71 — fail-closed four-workflow runtime and dependency screening.

This checks source-level trigger coverage and known subprocess Python scripts.
It does not execute remote custody or prove full dynamic import resolution.
"""
import ast,json,re,sys
from pathlib import Path
from brace_import_closure_v70 import audit as static_closure
from brace_workflow_inventory_v69 import audit as workflow_inventory

FOCUS=(52,54,60,61)
WORKFLOW_PATH=re.compile(r"^      - '([^']+)'$")
DYNAMIC=re.compile(r"\bimport\s*\(\s*(?!['\"])|\brequire\s*\(\s*(?!['\"])")
SCRIPT=re.compile(r'\bconst\s+SCRIPT\s*=\s*join\s*\(\s*dirname\s*\(\s*fileURLToPath\(import\.meta\.url\)\s*\)\s*,\s*["\x27]([^"\x27]+\.py)["\x27]\s*\)')
def hold(m):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+m)
def check(ok,m):
 if not ok:hold(m)
def audit(root):
 root=Path(root).resolve()
 base=static_closure(root)
 repository=workflow_inventory(root)
 check(not repository["braceTriggerFaults"],"repository-wide BRACE trigger regression")
 check(base["qualifiedWorkflows"]==4,"incomplete static closure")
 rows=[]
 for version in FOCUS:
  wf=(root/f".github/workflows/brace-v{version}.yml").read_text()
  lines=wf.split("\n    paths:\n",1)[1].split("\n  workflow_dispatch:\n",1)[0].splitlines()
  matches=[WORKFLOW_PATH.fullmatch(l) for l in lines]
  check(all(matches),"unexpected nonliteral push path")
  paths={m.group(1) for m in matches}
  module_paths=sorted(p for p in paths if p.startswith("research/brace/") and p.endswith((".mjs",".js")))
  dynamic=[]
  runtime=[]
  for relative in module_paths:
   source=(root/relative).read_text(encoding="utf-8")
   if DYNAMIC.search(source):dynamic.append(relative)
   for name in SCRIPT.findall(source):
    target=(root/relative).parent/name
    target_rel=target.relative_to(root).as_posix()
    check(target.is_file(),"referenced Python subprocess script missing "+target_rel)
    check(target_rel in paths,"untriggered Python subprocess dependency "+target_rel)
    # Parsing the script verifies syntactic integrity, not package availability.
    ast.parse(target.read_text(encoding="utf-8"),filename=target_rel)
    runtime.append({"owner":relative,"pythonScript":target_rel})
  rows.append({"version":version,"staticModules":len(module_paths),
   "dynamicImportCandidates":dynamic,"pythonSubprocessReferences":runtime})
 return {"status":"HOLD_DYNAMIC_DEPENDENCY_REVIEW" if any(x["dynamicImportCandidates"] for x in rows)
         else "RUNTIME_PATHS_SCREENED_FINALITY_HOLD",
   "repositoryWorkflows":repository["workflowCount"],
   "braceWorkflows":repository["braceWorkflows"],
   "nonBraceBroadWorkflowCount":len(repository["nonBraceBroadWorkflowNames"]),
   "braceTriggerFaults":repository["braceTriggerFaults"],
   "focus":rows,"dynamicResolutionProven":False,"fullPythonImportClosureProven":False,
   "externalExecutionProven":False,"independentCustodyProven":False,
   "physicalRecoveryProven":False,"externalFinality":"HOLD"}
if __name__=="__main__":
 try:
  check(len(sys.argv)==2,"usage: python brace_runtime_screen_v71.py repo-root")
  print(json.dumps(audit(sys.argv[1]),sort_keys=True))
 except Exception as exc:
  print(str(exc),file=sys.stderr);sys.exit(1)
