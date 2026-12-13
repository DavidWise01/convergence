#!/usr/bin/env python3
"""BRACE v63: verify bounded historical workflow trigger repair, observation only."""
import json,re,sys
from pathlib import Path
EXPECTED={
49:["brace-custody-admission-v49.mjs","brace-custody-admission-v49.test.mjs","BRACE-V49-INDEPENDENT-CUSTODY.md","brace-ledger.mjs"],
50:["brace-succession-v50.mjs","brace-succession-v50.test.mjs","brace-custody-admission-v49.mjs","brace-custody-admission-v49.test.mjs","brace-ledger.mjs","BRACE-V50-SIGNED-SUCCESSION.md"],
51:["sqlite_durable_v51.py","test_sqlite_durable_v51.py","BRACE-V51-LOCAL-DURABLE-RECOVERY.md"],
52:["brace-external-highwater-v52.mjs","brace-external-highwater-v52.test.mjs","sqlite_durable_v51.py","test_sqlite_durable_v51.py","brace-live-readback-v33.mjs","brace-cross-origin-v23.mjs","brace-ledger.mjs","BRACE-V52-DUAL-EXTERNAL-HIGHWATER.md","brace-sqlite-v15.mjs","brace-service-enrollment-v24.mjs","brace-operator-custody-v25.mjs","brace-recovery-challenge-v26.mjs","brace-retained-recovery-v27.mjs","brace-reciprocal-escrow-v28.mjs","brace-cold-start-v29.mjs","brace-external-custody-v30.mjs","brace-administrator-v31.mjs","brace-offhost-highwater-v32.mjs","sqlite_cas_v15.py"],
53:["brace-custodian-independence-v53.mjs","brace-custodian-independence-v53.test.mjs","brace-ledger.mjs","BRACE-V53-CUSTODIAN-INDEPENDENCE.md"],
54:["brace-recovery-originals-v54.mjs","brace-recovery-originals-v54.test.mjs","brace-live-readback-v33.mjs","brace-cross-origin-v23.mjs","brace-ledger.mjs","BRACE-V54-IMMUTABLE-RECOVERY-ORIGINALS.md","brace-sqlite-v15.mjs","brace-service-enrollment-v24.mjs","brace-operator-custody-v25.mjs","brace-recovery-challenge-v26.mjs","brace-retained-recovery-v27.mjs","brace-reciprocal-escrow-v28.mjs","brace-cold-start-v29.mjs","brace-external-custody-v30.mjs","brace-administrator-v31.mjs","brace-offhost-highwater-v32.mjs","sqlite_cas_v15.py"],
55:["brace_local_ceremony_v55.py","test_brace_local_ceremony_v55.py","sqlite_durable_v51.py","BRACE-V55-LOCAL-RESTORE-CEREMONY.md"],
56:["brace-offline-recovery-v56.mjs","brace-offline-recovery-v56.test.mjs","brace-ledger.mjs","BRACE-V56-OFFLINE-RECOVERY.md"],
57:["brace-enrollment-v57.mjs","brace-enrollment-v57.test.mjs","brace-ledger.mjs","BRACE-V57-INDEPENDENT-ENROLLMENT.md"],
58:["brace_evidence_intake_v58.py","test_brace_evidence_intake_v58.py","BRACE-V58-EXTERNAL-EVIDENCE-HANDOFF.md"]
}
def hold(why):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+why)
def verify(workflows):
 if type(workflows)!=dict or set(workflows)!=set(EXPECTED):hold("incomplete workflow inventory")
 results=[]
 for ver,names in EXPECTED.items():
  source=workflows[ver]
  if type(source)!=str or source.count("\n  workflow_dispatch:\n")!=1:hold("missing manual dispatch")
  sections=source.split("\n    paths:\n")
  if len(sections)!=2 or not source.startswith("name: "):hold("invalid workflow path header")
  path_section=sections[1].split("\n  workflow_dispatch:\n")[0]
  actual=[]
  for line in path_section.splitlines():
   found=re.fullmatch(r"      - '([^']+)'",line)
   if not found:hold("nonliteral path in workflow "+str(ver))
   path=found.group(1)
   if "*" in path or "?" in path or ".." in path:hold("broad or escaping trigger")
   actual.append(path)
  desired={"research/brace/"+p for p in names}
  desired.add(".github/workflows/brace-v"+str(ver)+".yml")
  if len(actual)!=len(set(actual)) or set(actual)!=desired:hold("unexpected path or omitted dependency")
  results.append({"version":ver,"scopedPaths":len(actual),"wildcard":False})
 return {"status":"TEN_HISTORICAL_WORKFLOWS_SCOPED_FINALITY_HOLD",
         "workflowsChecked":len(results),"workflows":results,
         "existingRunsCancelled":False,"CIQualified":False,
         "independentCustodyProven":False,"physicalRecoveryProven":False,
         "externalFinality":"HOLD"}
def from_repo(root):
 return {v:(Path(root)/f".github/workflows/brace-v{v}.yml").read_text(encoding="utf-8")
         for v in EXPECTED}
if __name__=="__main__":
 try:
  if len(sys.argv)!=2:hold("usage: python brace_ci_scope_v63.py repo-root")
  print(json.dumps(verify(from_repo(sys.argv[1])),sort_keys=True))
 except Exception as e:
  print(str(e),file=sys.stderr);sys.exit(1)
