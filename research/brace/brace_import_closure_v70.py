#!/usr/bin/env python3
"""BRACE v70: fail-closed static relative-import closure for four CI workflows."""
import json,re,sys
from pathlib import Path
VERSIONS=(52,54,60,61)
PATH=re.compile(r"^      - '([^']+)'$")
IMPORT=re.compile(r"""(?:\bfrom\s*|\bimport\s*|\bimport\s*\(|\brequire\s*\()\s*['"]([.][^'"]+)['"]""")
def hold(m):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+m)
def audit(root):
 root=Path(root).resolve()
 rows=[]
 for version in VERSIONS:
  filename=root/f".github/workflows/brace-v{version}.yml"
  content=filename.read_text(encoding="utf-8")
  if content.count("\n    paths:\n")!=1 or content.count("\n  workflow_dispatch:\n")!=1:
   hold("workflow path or manual-dispatch definition ambiguous")
  pathlines=content.split("\n    paths:\n",1)[1].split("\n  workflow_dispatch:\n",1)[0].splitlines()
  matches=[PATH.fullmatch(line) for line in pathlines]
  if not all(matches):hold("unsupported workflow path syntax")
  paths=[m.group(1) for m in matches]
  if len(paths)!=len(set(paths)) or any("*" in x or "?" in x or ".." in x for x in paths):
   hold("broad, duplicate or escaping trigger")
  pathset=set(paths)
  if f".github/workflows/brace-v{version}.yml" not in pathset:
   hold("self workflow path missing")
  for item in paths:
   if not (root/item).is_file():hold("referenced trigger file missing: "+item)
  sources=[p for p in paths if p.startswith("research/brace/") and p.endswith((".mjs",".js"))]
  reached=set();stack=list(sources)
  while stack:
   p=stack.pop()
   if p in reached:continue
   reached.add(p)
   full=(root/p).resolve()
   try:full.relative_to(root)
   except ValueError:hold("module outside repository")
   if not full.is_file():hold("missing relative module: "+p)
   source=full.read_text(encoding="utf-8")
   for ref in IMPORT.findall(source):
    candidate=(full.parent/ref).resolve()
    try:relative=candidate.relative_to(root).as_posix()
    except ValueError:hold("import escape: "+ref)
    if not candidate.is_file():hold("relative import missing: "+relative)
    if relative not in pathset:hold("trigger omits dependency: "+relative)
    if relative not in reached:stack.append(relative)
  rows.append({"version":version,"sources":len(sources),"reachableModules":len(reached),"triggerCount":len(paths)})
 return {"status":"FOUR_STATIC_IMPORT_CLOSURES_SCREENED_FINALITY_HOLD",
  "qualifiedWorkflows":len(rows),"workflowEvidence":rows,
  "dynamicImportsProven":False,"runtimeCIProven":False,
  "independentCustodyProven":False,"physicalRecoveryProven":False,
  "externalFinality":"HOLD"}
if __name__=="__main__":
 try:print(json.dumps(audit(sys.argv[1] if len(sys.argv)==2 else "."),sort_keys=True))
 except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
