#!/usr/bin/env python3
"""BRACE v67: audit v9-v18 exact cumulative workflow trigger scope."""
import json,re,sys
from pathlib import Path
VERSIONS=tuple(range(9,19))
TEST=re.compile(r"research/brace/([\w.-]+\.test\.mjs)")
PATH=re.compile(r"      - '([^']+)'")
def deny(message):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+message)
def check(predicate,message):
 if not predicate:deny(message)
def audit(workflows,existing=None):
 check(type(workflows) is dict and set(workflows)==set(VERSIONS),"incomplete historical workflow inventory")
 observations=[]
 for v in VERSIONS:
  body=workflows[v]
  check(type(body) is str and body.startswith("name: ") and
        body.count("\n  workflow_dispatch:\n")==1 and
        body.count("\n    paths:\n")==1 and "\njobs:" in body,
        "invalid workflow or missing manual dispatch")
  header=body.split("\n  workflow_dispatch:\n",1)[0]
  pathlines=header.split("\n    paths:\n",1)[1].splitlines()
  parsed=[PATH.fullmatch(line) for line in pathlines]
  check(all(parsed),"nonliteral path filter")
  paths=[m.group(1) for m in parsed]
  check(len(paths)==len(set(paths)) and
        not any(any(sym in p for sym in ("*","?","..")) for p in paths),
        "wildcard, path traversal or duplicate")
  command=body.split("\njobs:",1)[1]
  tests=set(TEST.findall(command))
  check(len(tests)==v,"cumulative test count changed")
  expected={"research/brace/"+t for t in tests}
  expected.update("research/brace/"+t.replace(".test.mjs",".mjs") for t in tests)
  expected.add(".github/workflows/brace-v%d.yml"%v)
  check(expected.issubset(paths),"source or test file trigger missing")
  check(all(p.startswith("research/brace/") or
            p==".github/workflows/brace-v%d.yml"%v for p in paths),
        "foreign trigger path")
  if existing is not None:
   check(all(p.removeprefix("research/brace/") in existing for p in paths
          if p.startswith("research/brace/")),"nonexistent triggered file")
  observations.append({"version":v,"cumulativeTests":len(tests),"triggerPaths":len(paths)})
 return {"status":"TEN_HISTORICAL_TRIGGERS_SCREENED_FINALITY_HOLD",
  "workflowCount":len(observations),"observations":observations,
  "CIExecuted":False,"externalCustodyProven":False,
  "physicalColdRecoveryProven":False,"externalFinality":"HOLD"}
def from_repo(root):
 root=Path(root)
 files={p.name for p in (root/"research/brace").iterdir() if p.is_file()}
 return audit({v:(root/f".github/workflows/brace-v{v}.yml").read_text(encoding="utf8")
               for v in VERSIONS},files)
if __name__=="__main__":
 try:
  check(len(sys.argv)==2,"usage: brace_ci_scope_v67.py repo-root")
  print(json.dumps(from_repo(sys.argv[1]),sort_keys=True))
 except Exception as exc:
  print(str(exc),file=sys.stderr);sys.exit(1)
