#!/usr/bin/env python3
"""BRACE v74: exact GitHub artifact readback, cross-run module continuity, provisional highwater.

GitHub Actions and its artifact service share an administrative domain. This verifier
does NOT infer independent witness admission or off-host retention from their outputs.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import urllib.request
import zipfile

SUITES=("v52","v54","v60","v61")
ROLES=("a","b")
ARTIFACTS=("brace-v73-observation-a","brace-v73-observation-b","brace-v73-two-job-comparison")

def hold(reason):raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+reason)
def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def valid_sha(x,n):return isinstance(x,str) and len(x)==n and all(c in "0123456789abcdef" for c in x)
def check(ok,reason):
 if not ok:hold(reason)

def check_receipt(receipt,role,commit,run_id):
 check(receipt.get("schema")=="BRACE-v73-v8-coverage-observation-v1","wrong v73 receipt schema")
 check(receipt.get("role")==role and receipt.get("commit")==commit and
       receipt.get("githubRunId")==str(run_id),"receipt origin substitution")
 check(receipt.get("externalFinality")=="HOLD" and
       receipt.get("notIndependentWitness") is True and
       receipt.get("fullLoadedModuleAttestation") is False,"false receipt finality")
 check(isinstance(receipt.get("suites"),dict) and set(receipt["suites"])==set(SUITES),"incomplete source suites")
 check(receipt.get("receiptSha256")==digest(canonical({k:v for k,v in receipt.items() if k!="receiptSha256"})),
       "receipt canonical digest altered")
 for suite in SUITES:
  item=receipt["suites"][suite]
  sources=item.get("observedModules")
  check(item.get("exitCode")==0 and isinstance(sources,dict) and len(sources)>0,
        "unqualified process/module inventory")
  check(all(p.startswith("research/brace/") and valid_sha(h,64) for p,h in sources.items()),
        "unqualified module hash")
 return True

def check_comparison(record,commit,run_id):
 check(record.get("status")=="TWO_CI_JOB_MODULE_RECEIPTS_MATCH_FINALITY_HOLD",
       "wrong comparison status")
 check(record.get("commit")==commit and record.get("githubRunId")==str(run_id),
       "comparison origin mismatch")
 check(record.get("sameAdministrativeDomain") is True and
       record.get("independentWitness") is False and
       record.get("externalFinality")=="HOLD","false comparison independence")
 check(set(record.get("suites",{}))==set(SUITES),"missing compared suites")
 return True

def reconcile(records):
 check(isinstance(records,list) and len(records)==2,"exactly two distinct historical runs required")
 check(records[0]["runId"]<records[1]["runId"],"nonmonotone run highwater")
 outputs=[]
 for rec in records:
  rid=rec.get("runId")
  commit=rec.get("commit")
  check(isinstance(rid,int) and rid>0 and valid_sha(commit,40),"invalid run pin")
  a=rec["receipts"]["a"];b=rec["receipts"]["b"]
  check_receipt(a,"a",commit,rid);check_receipt(b,"b",commit,rid)
  compare=rec["comparison"]
  check_comparison(compare,commit,rid)
  for suite in SUITES:
   one=a["suites"][suite]["observedModules"]
   two=b["suites"][suite]["observedModules"]
   check(one==two,"intra-run module disagreement "+suite)
   check(compare["suites"][suite].get("manifestSha256")==digest(canonical(one)),
         "comparison does not match raw observed modules")
   check(compare["suites"][suite].get("modulesMatched")==len(one),"comparison count mismatch")
  outputs.append({suite:a["suites"][suite]["observedModules"] for suite in SUITES})
  rec["sourceManifests"]=outputs[-1]
 check(outputs[0]==outputs[1],"cross-run module inventory changed")
 return {suite:{"modules":len(outputs[0][suite]),"manifestSha256":digest(canonical(outputs[0][suite]))} for suite in SUITES}

def checkpoint(records):
 modules=reconcile(records)
 evidence=[{"runId":r["runId"],"commit":r["commit"],
    "artifacts":{key:{"id":r["artifacts"][key]["id"],"zipSha256":r["artifacts"][key]["digest"]}
                 for key in ARTIFACTS}} for r in records]
 base={"schema":"BRACE-v74-provisional-highwater-v1",
   "predecessorCheckpointSha256":None,"highwaterRunId":records[-1]["runId"],
   "retainedOrigin":"GITHUB_ONLY","evidence":evidence,"moduleContinuity":modules,
   "oneUseExternalChallengeConsumed":False,"independentWitnessSignature":None,
   "offhostRetainedCheckpointReadback":False,"physicalRecoveryProven":False,
   "externalFinality":"HOLD"}
 base["checkpointSha256"]=digest(canonical(base))
 return base

def validate_manifest(manifest):
 check(manifest.get("schema")=="BRACE-v74-pinned-inputs-v1","invalid pinned input schema")
 runs=manifest.get("runs")
 check(isinstance(runs,list) and len(runs)==2,"two run pins required")
 ids=[]
 for run in runs:
  rid=run.get("runId");commit=run.get("commit")
  check(isinstance(rid,int) and rid>0 and valid_sha(commit,40),"invalid run evidence pin")
  ids.append(rid)
  art=run.get("artifacts")
  check(isinstance(art,dict) and set(art)==set(ARTIFACTS),"incomplete pinned artifact manifest")
  for name,pin in art.items():
   check(isinstance(pin.get("id"),int) and pin["id"]>0 and valid_sha(pin.get("digest"),64),
         "invalid artifact pin "+name)
 check(ids[0]<ids[1],"backward or duplicate historical runs")
 return runs

def extract_zip(data,name):
 try:
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   contents=z.namelist()
   check(len(contents)==1 and contents[0].endswith(".json"),"unexpected artifact ZIP structure")
   info=z.getinfo(contents[0])
   check(info.file_size<2_000_000,"artifact entry too large")
   return json.loads(z.read(contents[0]))
 except (zipfile.BadZipFile,KeyError,json.JSONDecodeError) as e:hold("invalid artifact ZIP "+name+": "+str(e))

def github_json(url,token):
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+token,
   "Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28",
   "User-Agent":"brace-v74-evidence-verifier"})
 with urllib.request.urlopen(req,timeout=25) as resp:return json.load(resp)

def github_bytes(url,token):
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+token,
   "Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28",
   "User-Agent":"brace-v74-evidence-verifier"})
 with urllib.request.urlopen(req,timeout=30) as resp:
  data=resp.read(4_000_001)
 check(len(data)<=4_000_000,"oversized artifact archive")
 return data

def fetch_pins(manifest,token):
 check(isinstance(token,str) and len(token)>10,"GitHub read token missing")
 records=[]
 for run in validate_manifest(manifest):
  rid=run["runId"];commit=run["commit"]
  status=github_json(f"https://api.github.com/repos/DavidWise01/convergence/actions/runs/{rid}",token)
  check(status.get("id")==rid and status.get("head_sha")==commit and
        status.get("status")=="completed" and status.get("conclusion")=="success",
        "historical Actions run not completed SUCCESS at pinned commit")
  listing=github_json(f"https://api.github.com/repos/DavidWise01/convergence/actions/runs/{rid}/artifacts?per_page=100",token)
  artifacts={x["name"]:x for x in listing.get("artifacts",[])}
  payloads={}
  for name,pin in run["artifacts"].items():
   remote=artifacts.get(name)
   check(remote is not None and remote.get("id")==pin["id"] and
         remote.get("digest")=="sha256:"+pin["digest"] and not remote.get("expired"),
         "artifact metadata mismatch "+name)
   data=github_bytes(f"https://api.github.com/repos/DavidWise01/convergence/actions/artifacts/{pin['id']}/zip",token)
   check(digest(data)==pin["digest"],"artifact ZIP bytes mismatched pinned digest "+name)
   payloads[name]=extract_zip(data,name)
  records.append({"runId":rid,"commit":commit,"artifacts":run["artifacts"],
    "receipts":{role:payloads["brace-v73-observation-"+role] for role in ROLES},
    "comparison":payloads["brace-v73-two-job-comparison"]})
 return records

def from_extracted(manifest,root):
 """Cross-run artifact reads through actions/download-artifact; ZIP integrity is action-managed."""
 records=[]
 for run in validate_manifest(manifest):
  rid=run["runId"];commit=run["commit"]
  directory=Path(root)/str(rid)
  payload={}
  for name in ARTIFACTS:
   sub=directory/name
   check(sub.is_dir(),"expected downloaded artifact directory missing "+str(sub))
   files=[p for p in sub.iterdir() if p.is_file()]
   check(len(files)==1 and files[0].suffix==".json","unexpected extracted artifact contents "+name)
   check(files[0].stat().st_size<2_000_000,"oversized extracted receipt")
   payload[name]=json.loads(files[0].read_text(encoding="utf-8"))
  records.append({"runId":rid,"commit":commit,"artifacts":run["artifacts"],
    "receipts":{role:payload["brace-v73-observation-"+role] for role in ROLES},
    "comparison":payload["brace-v73-two-job-comparison"]})
 return records

def main():
 p=argparse.ArgumentParser();p.add_argument("--manifest",required=True)
 p.add_argument("--output",required=True);p.add_argument("--token-env",default="GITHUB_TOKEN");p.add_argument("--extracted-root")
 a=p.parse_args()
 manifest=json.loads(Path(a.manifest).read_text())
 records=from_extracted(manifest,a.extracted_root) if a.extracted_root else fetch_pins(manifest,os.environ.get(a.token_env,""))
 result=checkpoint(records)
 dest=Path(a.output);check(dest.parent.is_dir(),"checkpoint output parent missing")
 dest.write_bytes(canonical(result)+b"\n")
 check(json.loads(dest.read_text())==result,"readback mismatch")
 print(json.dumps({"status":"TWO_HISTORICAL_RUNS_RECONCILED_PROVISIONAL_HIGHWATER_HOLD",
   "retrievalMode":"ACTION_EXTRACTED_RECEIPTS_ZIP_DIGEST_NOT_REVALIDATED" if a.extracted_root else "EXACT_ZIP_BYTES_VERIFIED",
   "highwaterRunId":result["highwaterRunId"],"checkpointSha256":result["checkpointSha256"],
   "suites":result["moduleContinuity"],"externalFinality":"HOLD"},sort_keys=True))
if __name__=="__main__":
 try:main()
 except Exception as exc:print(str(exc),file=sys.stderr);sys.exit(1)
