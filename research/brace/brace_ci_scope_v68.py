#!/usr/bin/env python3
"""BRACE v68: audit earliest BRACE workflow scope, observation only."""
import json,re,sys
from pathlib import Path
VERSIONS=tuple(range(1,9))
TEST=re.compile(r"research/brace/([\w.-]+\.test\.mjs)")
TRIGGER=re.compile(r"      - '([^']+)'")
def stop(reason): raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+reason)
def require(ok,reason):
 if not ok:stop(reason)
def workflow_name(v):return "brace-receipts.yml" if v==1 else f"brace-v{v}.yml"
def audit(workflows,existing=None):
 require(type(workflows) is dict and set(workflows)==set(VERSIONS),"incomplete workflow inventory")
 rows=[]
 for version in VERSIONS:
  body=workflows[version]
  require(type(body) is str and body.startswith("name: ") and
          body.count("\n  workflow_dispatch:\n")==1 and
          body.count("\n    paths:\n")==1 and "\njobs:" in body,
          "invalid workflow format or missing manual dispatch")
  top=body.split("\n  workflow_dispatch:\n",1)[0]
  matches=[TRIGGER.fullmatch(s) for s in top.split("\n    paths:\n",1)[1].splitlines()]
  require(all(matches),"unquoted or nonliteral push trigger")
  paths=[m.group(1) for m in matches]
  require(len(paths)==len(set(paths)) and
          not any(any(x in p for x in ("*","?","..")) for p in paths),
          "duplicate, broad or escaping trigger")
  tests=set(TEST.findall(body.split("\njobs:",1)[1]))
  require(len(tests)==version,"original cumulative test inventory changed")
  required={"research/brace/"+t for t in tests}
  required.update("research/brace/"+t.replace(".test.mjs",".mjs") for t in tests)
  required.add(".github/workflows/"+workflow_name(version))
  require(required.issubset(paths),"cumulative test/source or own workflow trigger missing")
  require(all(p.startswith("research/brace/") or p==".github/workflows/"+workflow_name(version)
              for p in paths),"unrelated trigger path")
  if existing is not None:
   require(all(p.removeprefix("research/brace/") in existing
          for p in paths if p.startswith("research/brace/")),"source file missing")
  rows.append({"version":version,"cumulativeTests":len(tests),"triggerPaths":len(paths)})
 return {"status":"EIGHT_EARLY_WORKFLOW_SCOPES_SCREENED_FINALITY_HOLD",
         "workflowsScreened":len(rows),"observations":rows,
         "CIExecuted":False,"independentCustodyProven":False,
         "physicalColdRecoveryProven":False,"externalFinality":"HOLD"}
def from_root(root):
 root=Path(root)
 existing={f.name for f in (root/"research/brace").iterdir() if f.is_file()}
 return audit({v:(root/".github/workflows"/workflow_name(v)).read_text(encoding="utf-8")
               for v in VERSIONS},existing)
if __name__=="__main__":
 try:
  require(len(sys.argv)==2,"usage: brace_ci_scope_v68.py repo-root")
  print(json.dumps(from_root(sys.argv[1]),sort_keys=True))
 except Exception as exc:
  print(str(exc),file=sys.stderr);sys.exit(1)
