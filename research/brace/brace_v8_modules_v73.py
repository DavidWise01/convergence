#!/usr/bin/env python3
"""BRACE v73: V8-coverage-observed module hashes across two CI job executions.
Unsigned GitHub-hosted observation; no independent external witness or physical finality.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, urllib.parse
from pathlib import Path

SUITES={
 "v52":"research/brace/brace-external-highwater-v52.test.mjs",
 "v54":"research/brace/brace-recovery-originals-v54.test.mjs",
 "v60":"research/brace/brace-ci-admission-v60.test.mjs",
 "v61":"research/brace/brace-ci-diagnostics-v61.test.mjs",
}
def hold(why): raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+why)
def sha(data):return hashlib.sha256(data).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def full_sha(text):return isinstance(text,str) and len(text)==40 and all(c in "0123456789abcdef" for c in text)
def coverage_modules(root,folder):
 root=root.resolve()
 modules={}
 files=sorted(folder.rglob("*.json"))
 if not files:hold("no V8 coverage files emitted")
 for item in files:
  obj=json.loads(item.read_text(encoding="utf-8"))
  if not isinstance(obj.get("result"),list):hold("malformed V8 coverage result")
  for record in obj["result"]:
   url=record.get("url")
   if not isinstance(url,str) or not url.startswith("file://"):continue
   parsed=urllib.parse.urlsplit(url)
   if parsed.netloc not in ("","localhost"):continue
   source=Path(urllib.parse.unquote(parsed.path)).resolve()
   try:relative=source.relative_to(root).as_posix()
   except ValueError:continue
   if not relative.startswith("research/brace/") or not relative.endswith((".mjs",".js")):continue
   if not source.is_file():hold("V8 reported removed source "+relative)
   modules[relative]=sha(source.read_bytes())
 return dict(sorted(modules.items()))
def observed(root,commit,run_id,attempt,role,runner=subprocess.run):
 root=Path(root).resolve()
 if not full_sha(commit) or not str(run_id).isdigit() or int(run_id)<=0:hold("unpinned commit/run")
 if not str(attempt).isdigit() or int(attempt)<=0 or role not in ("a","b"):hold("invalid attempt or job role")
 observations={}
 for suite,entry in SUITES.items():
  with tempfile.TemporaryDirectory(prefix="brace-v73-") as tmp:
   env=os.environ.copy();env["NODE_V8_COVERAGE"]=tmp
   command=["node","--test",entry]
   try:proc=runner(command,cwd=str(root),env=env,capture_output=True,timeout=180,check=False)
   except subprocess.TimeoutExpired:hold("test timeout: "+suite)
   if proc.returncode!=0:hold("real Node test failed: "+suite)
   if not isinstance(proc.stdout,bytes) or not isinstance(proc.stderr,bytes):hold("process output not bytes")
   modules=coverage_modules(root,Path(tmp))
   if entry not in modules:hold("V8 missing test entry: "+suite)
   source_name=entry.replace(".test.mjs",".mjs")
   if source_name not in modules:hold("V8 missing application module: "+suite)
   observations[suite]={"command":command,"exitCode":0,"stdoutSha256":sha(proc.stdout),
      "stderrSha256":sha(proc.stderr),"observedModules":modules}
 payload={"schema":"BRACE-v73-v8-coverage-observation-v1","commit":commit,
   "githubRunId":str(run_id),"attempt":str(attempt),"role":role,
   "suites":observations,"observationMethod":"NODE_V8_COVERAGE file URLs",
   "notIndependentWitness":True,"fullLoadedModuleAttestation":False,
   "physicalRecoveryProven":False,"externalFinality":"HOLD"}
 payload["receiptSha256"]=sha(canonical(payload))
 return payload
def validate(receipt,root):
 if not isinstance(receipt,dict) or receipt.get("schema")!="BRACE-v73-v8-coverage-observation-v1":hold("invalid schema")
 if receipt.get("externalFinality")!="HOLD" or receipt.get("notIndependentWitness") is not True or receipt.get("fullLoadedModuleAttestation") is not False or receipt.get("physicalRecoveryProven") is not False:hold("invalid trust declaration")
 if not full_sha(receipt.get("commit")) or receipt.get("role") not in ("a","b"):hold("invalid original identity")
 if not str(receipt.get("githubRunId","")).isdigit() or not str(receipt.get("attempt","")).isdigit():hold("run identity absent")
 if not isinstance(receipt.get("suites"),dict) or set(receipt["suites"])!=set(SUITES):hold("missing suite")
 root=Path(root).resolve()
 for suite,entry in SUITES.items():
  rec=receipt["suites"][suite]
  if rec.get("command")!=["node","--test",entry] or rec.get("exitCode")!=0:hold("command or exit substituted")
  modules=rec.get("observedModules")
  if not isinstance(modules,dict) or entry not in modules or entry.replace(".test.mjs",".mjs") not in modules:hold("missing V8 module evidence")
  for path,h in modules.items():
   target=(root/path).resolve()
   try:target.relative_to(root)
   except ValueError:hold("path escape")
   if not path.startswith("research/brace/") or not target.is_file() or sha(target.read_bytes())!=h:hold("module hash mismatch: "+path)
  for stream in ("stdoutSha256","stderrSha256"):
   digest=rec.get(stream)
   if not isinstance(digest,str) or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):hold("invalid stream hash")
 if receipt.get("receiptSha256")!=sha(canonical({k:v for k,v in receipt.items() if k!="receiptSha256"})):hold("receipt hash mismatch")
 return True
def compare(a,b,root):
 validate(a,root);validate(b,root)
 if a["role"]==b["role"] or {a["role"],b["role"]}!={"a","b"}:hold("not two different CI jobs")
 if a["commit"]!=b["commit"] or a["githubRunId"]!=b["githubRunId"] or a["attempt"]!=b["attempt"]:hold("different job execution contexts")
 summaries={}
 for suite in SUITES:
  one=a["suites"][suite]["observedModules"];two=b["suites"][suite]["observedModules"]
  if one!=two:hold("cross-job module inventory mismatch "+suite)
  summaries[suite]={"modulesMatched":len(one),"manifestSha256":sha(canonical(one))}
 return {"status":"TWO_CI_JOB_MODULE_RECEIPTS_MATCH_FINALITY_HOLD",
  "commit":a["commit"],"githubRunId":a["githubRunId"],"attempt":a["attempt"],
  "jobRoles":["a","b"],"suites":summaries,
  "sameAdministrativeDomain":True,"independentWitness":False,
  "completeRuntimeAttestation":False,"physicalRecoveryProven":False,"externalFinality":"HOLD"}
def main():
 p=argparse.ArgumentParser()
 sub=p.add_subparsers(dest="task",required=True)
 c=sub.add_parser("capture");c.add_argument("--root",default=".");c.add_argument("--commit",required=True)
 c.add_argument("--run-id",required=True);c.add_argument("--attempt",required=True)
 c.add_argument("--role",choices=["a","b"],required=True);c.add_argument("--out",required=True)
 k=sub.add_parser("compare");k.add_argument("--root",default=".");k.add_argument("--a",required=True)
 k.add_argument("--b",required=True);k.add_argument("--out",required=True)
 args=p.parse_args()
 if args.task=="capture":data=observed(args.root,args.commit,args.run_id,args.attempt,args.role)
 else:data=compare(json.loads(Path(args.a).read_text()),json.loads(Path(args.b).read_text()),args.root)
 Path(args.out).write_bytes(canonical(data)+b"\n")
 print(json.dumps({"status":data["status"] if "status" in data else "V8_RECEIPT_CAPTURED_FINALITY_HOLD",
   "sha256":sha(canonical(data)),"externalFinality":"HOLD"},sort_keys=True))
if __name__=="__main__":
 try:main()
 except Exception as exc:print(str(exc),file=sys.stderr);sys.exit(1)
