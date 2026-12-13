#!/usr/bin/env python3
"""BRACE v65: audit historical cumulative workflow trigger coverage, observation only."""
import json,re,sys
from pathlib import Path
VERSIONS=tuple(range(29,39))
TEST=re.compile(r"research/brace/([A-Za-z0-9._-]+\.test\.mjs)")
TRIGGER=re.compile(r"      - '([^']+)'")
def hold(reason):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+reason)
def check(ok,reason):
 if not ok:hold(reason)
def audit(workflows):
 check(type(workflows)==dict and set(workflows)==set(VERSIONS),"missing workflow inventory")
 observations=[]
 for v in VERSIONS:
  body=workflows[v]
  check(type(body)==str and body.startswith("name: ") and
        body.count("\n  workflow_dispatch:\n")==1 and
        body.count("\n    paths:\n")==1 and "\njobs:" in body,
        "workflow header or manual dispatch missing")
  prefix=body.split("\n  workflow_dispatch:\n",1)[0]
  lines=prefix.split("\n    paths:\n",1)[1].splitlines()
  matches=[TRIGGER.fullmatch(line) for line in lines]
  check(all(matches),"unquoted path filter")
  paths=[m.group(1) for m in matches]
  check(len(paths)==len(set(paths)) and
        not any(any(ch in p for ch in ("*","?","..")) for p in paths),
        "duplicate or broad path filter")
  tests=set(TEST.findall(body.split("\njobs:",1)[1]))
  check(len(tests)==v,"cumulative test list unexpectedly changed")
  wanted={"research/brace/"+name for name in tests}
  wanted.update("research/brace/"+name.replace(".test.mjs",".mjs") for name in tests)
  wanted.add(".github/workflows/brace-v%d.yml"%v)
  check(wanted.issubset(paths),"cumulative source or test trigger removed")
  check(all(p.startswith("research/brace/") or
            p==".github/workflows/brace-v%d.yml"%v for p in paths),
        "unexpected trigger directory")
  observations.append({"version":v,"testCount":len(tests),"pathCount":len(paths)})
 return {"status":"TEN_CUMULATIVE_TRIGGER_LISTS_SCREENED_FINALITY_HOLD",
         "workflowsScreened":10,"observations":observations,
         "testsExecuted":False,"historicalQueueReconciled":False,
         "physicalColdRecoveryProven":False,"externalFinality":"HOLD"}
def from_root(root):
 root=Path(root)
 return audit({v:(root/f".github/workflows/brace-v{v}.yml").read_text(encoding="utf8")
               for v in VERSIONS})
if __name__=="__main__":
 try:
  check(len(sys.argv)==2,"usage: scope-v65 repo-root")
  print(json.dumps(from_root(sys.argv[1]),sort_keys=True))
 except Exception as exc:
  print(str(exc),file=sys.stderr);sys.exit(1)
