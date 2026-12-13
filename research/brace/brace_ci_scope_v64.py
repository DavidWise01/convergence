#!/usr/bin/env python3
"""BRACE v64: audit v39-v48 cumulative CI trigger sets, read-only."""
import json,re,sys
from pathlib import Path
VERSIONS=tuple(range(39,49))
TEST=re.compile(r"research/brace/([A-Za-z0-9._/-]+\.test\.mjs)")
PATH=re.compile(r"      - '([^']+)'")
def hold(why):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+why)
def verify(workflows,known_files):
 if type(workflows)!=dict or set(workflows)!=set(VERSIONS):hold("incomplete workflow inventory")
 if type(known_files)!=set:hold("known repository file set missing")
 rows=[]
 for v in VERSIONS:
  body=workflows[v]
  if type(body)!=str or body.count("\n  workflow_dispatch:\n")!=1 or "  push:\n    paths:\n" not in body:
   hold("no unique push filter and manual dispatch")
  header=body.split("\n  workflow_dispatch:\n",1)[0]
  part=header.split("\n    paths:\n")
  if len(part)!=2:hold("noncanonical workflow header")
  paths=[]
  for line in part[1].splitlines():
   match=PATH.fullmatch(line)
   if not match:hold("nonliteral path trigger")
   p=match.group(1)
   if any(x in p for x in ("*","?","..")):hold("broad or escaping trigger")
   paths.append(p)
  if len(paths)!=len(set(paths)) or ".github/workflows/brace-v%d.yml"%v not in paths:
   hold("duplicate or missing self-trigger")
  if len(paths)>200:hold("oversized trigger list")
  # Extract exact test files from the actual job commands, not from a custom inventory alone.
  jobs=body.split("\njobs:",1)
  if len(jobs)!=2:hold("jobs absent")
  tests=set("research/brace/"+x for x in TEST.findall(jobs[1]))
  if not tests or len(tests)<v-2:hold("cumulative historical test suite reduced")
  if not tests.issubset(paths):hold("cumulative test file trigger missing")
  for p in paths:
   if p.startswith("research/brace/") and p.removeprefix("research/brace/") not in known_files:
    hold("missing listed dependency source")
  rows.append({"workflow":v,"paths":len(paths),"cumulativeTests":len(tests)})
 return {"status":"TEN_CUMULATIVE_TRIGGERS_SCREENED_FINALITY_HOLD",
  "workflowsScreened":len(rows),"observed":rows,"CIExecuted":False,
  "historicalQueueCleared":False,"physicalRecoveryProven":False,"externalFinality":"HOLD"}
def from_root(root):
 root=Path(root)
 known={p.name for p in (root/"research/brace").iterdir() if p.is_file()}
 return verify({v:(root/f".github/workflows/brace-v{v}.yml").read_text() for v in VERSIONS},known)
if __name__=="__main__":
 try:
  if len(sys.argv)!=2:hold("usage: scope-v64 repo-root")
  print(json.dumps(from_root(sys.argv[1]),sort_keys=True))
 except Exception as e:
  print(str(e),file=sys.stderr);sys.exit(1)
