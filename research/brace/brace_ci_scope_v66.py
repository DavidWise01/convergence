#!/usr/bin/env python3
"""BRACE v66: v19-v28 cumulative workflow trigger audit. No external finality claims."""
import json,re,sys
from pathlib import Path
VERSIONS=tuple(range(19,29))
TEST=re.compile(r"research/brace/([A-Za-z0-9._-]+\.test\.mjs)")
TRIGGER=re.compile(r"      - '([^']+)'")
def stop(message):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+message)
def check(ok,message):
 if not ok:stop(message)
def audit(workflows,existing_files=None):
 check(type(workflows) is dict and set(workflows)==set(VERSIONS),"incomplete workflow inventory")
 observations=[]
 for v in VERSIONS:
  content=workflows[v]
  check(type(content) is str and content.startswith("name: ") and
        content.count("\n  workflow_dispatch:\n")==1 and
        content.count("\n    paths:\n")==1 and "\njobs:" in content,
        "unexpected workflow syntax or missing manual dispatch")
  prefix=content.split("\n  workflow_dispatch:\n",1)[0]
  path_lines=prefix.split("\n    paths:\n",1)[1].splitlines()
  found=[TRIGGER.fullmatch(line) for line in path_lines]
  check(all(found),"unquoted or nonliteral workflow trigger")
  paths=[match.group(1) for match in found]
  check(len(paths)==len(set(paths)) and
        not any(any(ch in path for ch in ("*","?","..")) for path in paths),
        "duplicate or unsafe broad trigger")
  tests=set(TEST.findall(content.split("\njobs:",1)[1]))
  check(len(tests)==v,"cumulative test command coverage changed")
  required={"research/brace/"+name for name in tests}
  required.update("research/brace/"+name.replace(".test.mjs",".mjs") for name in tests)
  required.add(".github/workflows/brace-v%d.yml"%v)
  check(required.issubset(paths),"cumulative source/test or workflow trigger missing")
  check(all(path.startswith("research/brace/") or
            path==".github/workflows/brace-v%d.yml"%v for path in paths),
        "unrelated trigger path")
  if existing_files is not None:
   check(all(path.removeprefix("research/brace/") in existing_files
       for path in paths if path.startswith("research/brace/")),"nonexistent source trigger")
  observations.append({"version":v,"tests":len(tests),"triggers":len(paths)})
 return {"status":"TEN_SCOPED_CUMULATIVE_WORKFLOWS_FINALITY_HOLD",
         "workflowCount":len(observations),"observations":observations,
         "ciExecuted":False,"historicalRunsCancelled":False,
         "independentCustodyProven":False,"physicalRecoveryProven":False,
         "externalFinality":"HOLD"}
def from_root(root):
 root=Path(root)
 files={f.name for f in (root/"research/brace").iterdir() if f.is_file()}
 return audit({v:(root/f".github/workflows/brace-v{v}.yml").read_text(encoding="utf8")
               for v in VERSIONS},files)
if __name__=="__main__":
 try:
  check(len(sys.argv)==2,"usage: brace_ci_scope_v66.py repo-root")
  print(json.dumps(from_root(sys.argv[1]),sort_keys=True))
 except Exception as exc:
  print(str(exc),file=sys.stderr);sys.exit(1)
