#!/usr/bin/env python3
"""BRACE v62: static fail-closed GitHub Actions trigger-scope audit.
No GitHub Actions success, deployment, or real custody is inferred from YAML.
"""
import json,re,sys
from pathlib import Path
OWNERS={
 "59":("brace_provenance_v59.py","test_brace_provenance_v59.py","brace_evidence_intake_v58.py","BRACE-V59-PROVENANCE-RECONCILIATION.md"),
 "60":("brace-ci-admission-v60.mjs","brace-ci-admission-v60.test.mjs","BRACE-V60-HISTORICAL-CI-ADMISSION.md"),
 "61":("brace-ci-diagnostics-v61.mjs","brace-ci-diagnostics-v61.test.mjs","BRACE-V61-JOB-DIAGNOSTICS.md"),
 "62":("brace_ci_scope_v62.py","test_brace_ci_scope_v62.py","BRACE-V62-QUEUE-REPAIR.md")
}
def stop(reason): raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+reason)
def require(v,why):
 if not v: stop(why)
def audit(workflows):
 require(type(workflows)==dict and set(workflows)==set(OWNERS),"incomplete workflow inventory")
 observed=[]
 for version,owned in OWNERS.items():
  text=workflows[version]
  require(type(text)==str and len(text)<65536,"invalid workflow input")
  require(text.startswith("name: ") and "\non:\n  push:\n    paths:\n" in text,
          "missing explicit push path filter")
  require(text.count("\n  workflow_dispatch:\n")==1,"manual dispatch missing or duplicated")
  prefix=text.split("\n  workflow_dispatch:\n",1)[0]
  pathlines=prefix.split("\n    paths:\n",1)
  require(len(pathlines)==2,"invalid path declaration")
  actual=[]
  for line in pathlines[1].splitlines():
   require(re.fullmatch(r"      - '[^']+'",line) is not None,"nonliteral workflow path")
   path=line[9:-1]
   require("*" not in path and "?" not in path and ".." not in path,
           "broad or ambiguous push trigger")
   actual.append(path)
  expected={"research/brace/"+name for name in owned}
  expected.add(".github/workflows/brace-v"+version+".yml")
  require(len(actual)==len(set(actual)) and set(actual)==expected,
          "workflow dependencies or owned source paths mismatch")
  observed.append({"version":int(version),"triggerPaths":len(actual),"wildcard":False})
 return {"status":"SCOPED_WORKFLOW_TRIGGERS_SCREENED_FINALITY_HOLD",
         "scopedWorkflows":len(observed),"observed":observed,
         "existingQueuedRunsCancelled":False,"ciJobsSucceeded":False,
         "githubPagesDeployed":False,"externalFinality":"HOLD"}
def from_files(root):
 return {v:(Path(root)/(".github/workflows/brace-v"+v+".yml")).read_text()
         for v in OWNERS}
if __name__=="__main__":
 try:
  require(len(sys.argv)==2,"usage: python brace_ci_scope_v62.py repo-root")
  print(json.dumps(audit(from_files(sys.argv[1])),sort_keys=True))
 except Exception as e:
  print(str(e),file=sys.stderr);sys.exit(1)
