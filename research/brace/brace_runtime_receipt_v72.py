#!/usr/bin/env python3
"""BRACE v72: deterministic hashed receipts for actual CI test-process invocations.

A receipt records execution of pinned test commands, NOT physical custody, a signature,
loaded-module attestation, or independent finality. All observations fail closed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

TESTS = {
    "v52": "research/brace/brace-external-highwater-v52.test.mjs",
    "v54": "research/brace/brace-recovery-originals-v54.test.mjs",
    "v60": "research/brace/brace-ci-admission-v60.test.mjs",
    "v61": "research/brace/brace-ci-diagnostics-v61.test.mjs",
}
SOURCE = (
    "research/brace/brace_runtime_receipt_v72.py",
    "research/brace/test_brace_runtime_receipt_v72.py",
    *TESTS.values(),
)
def stop(reason):
    raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: " + reason)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",",":"), ensure_ascii=True).encode("utf-8")
def sha_files(root, paths):
    output={}
    for name in paths:
        target=(root/name).resolve()
        try: target.relative_to(root)
        except ValueError: stop("path escapes repository: "+name)
        if not target.is_file(): stop("missing original source: "+name)
        output[name]=digest(target.read_bytes())
    return output
def receipt_digest(receipt):
    return digest(canonical({k:v for k,v in receipt.items() if k!="receiptSha256"}))
def validate(receipt,root):
    if not isinstance(receipt,dict) or receipt.get("schema")!="BRACE-v72-runtime-receipt-v1":
        stop("unknown receipt schema")
    if receipt.get("externalFinality")!="HOLD" or receipt.get("physicalRecoveryProven") is not False:
        stop("invalid independent finality boundary")
    if receipt.get("signedByIndependentCustodian") is not False:
        stop("unfounded signature or custodian claim")
    commit=receipt.get("gitCommit")
    if not isinstance(commit,str) or len(commit)!=40 or any(c not in "0123456789abcdef" for c in commit):
        stop("unpinned or malformed full Git commit")
    executions=receipt.get("executions")
    if not isinstance(executions,list) or len(executions)!=len(TESTS):
        stop("incomplete test execution inventory")
    if set(x.get("suite") for x in executions if isinstance(x,dict))!=set(TESTS):
        stop("duplicate or unknown suite")
    for x in executions:
        if x.get("command")!=["node","--test",TESTS[x["suite"]]]:
            stop("test command substitution")
        if x.get("exitCode")!=0 or x.get("timedOut") is not False:
            stop("failed test cannot be accepted")
        if not isinstance(x.get("durationMs"),int) or x["durationMs"]<0:
            stop("invalid observed duration")
        for fld in ("stdoutSha256","stderrSha256"):
            val=x.get(fld)
            if not isinstance(val,str) or len(val)!=64 or any(c not in "0123456789abcdef" for c in val):
                stop("missing process stream hash")
    expected=set(SOURCE)
    hashes=receipt.get("sourceSha256")
    if not isinstance(hashes,dict) or not expected.issubset(hashes.keys()):
        stop("missing source evidence")
    if hashes!=sha_files(root,sorted(hashes)):
        stop("original source modified since execution")
    if receipt.get("receiptSha256")!=receipt_digest(receipt):
        stop("canonical receipt hash mismatch")
    return True
def execute(root,commit,run_id,attempt,runner=subprocess.run):
    root=Path(root).resolve()
    if not isinstance(commit,str) or len(commit)!=40 or any(c not in "0123456789abcdef" for c in commit):
        stop("full Git commit required")
    if not str(run_id).isdigit() or not str(attempt).isdigit() or int(run_id)<=0 or int(attempt)<=0:
        stop("positive CI run and attempt IDs required")
    sources=sha_files(root,sorted(set(SOURCE)))
    records=[]
    for suite,path in TESTS.items():
        command=["node","--test",path]
        try:
            import time
            start=time.monotonic_ns()
            result=runner(command,cwd=str(root),capture_output=True,timeout=120,check=False)
            elapsed=max(0,(time.monotonic_ns()-start)//1000000)
        except subprocess.TimeoutExpired:
            stop("timed out executing "+suite)
        if not isinstance(result.returncode,int) or result.returncode!=0:
            detail=result.stderr[-1200:] if isinstance(result.stderr,bytes) else b""
            stop("test process failed "+suite+": "+detail.decode("utf-8","replace"))
        if not isinstance(result.stdout,bytes) or not isinstance(result.stderr,bytes):
            stop("runner did not return byte streams")
        records.append({"suite":suite,"command":command,"exitCode":result.returncode,
            "timedOut":False,"durationMs":int(elapsed),
            "stdoutSha256":digest(result.stdout),"stderrSha256":digest(result.stderr)})
    receipt={"schema":"BRACE-v72-runtime-receipt-v1",
      "gitCommit":commit,"githubRunId":str(run_id),"githubRunAttempt":str(attempt),
      "sourceSha256":sources,"executions":records,
      "observationScope":"Four actual Node test subprocesses; source hashes attest bytes, not loaded modules",
      "signedByIndependentCustodian":False,"physicalRecoveryProven":False,
      "externalFinality":"HOLD"}
    receipt["receiptSha256"]=receipt_digest(receipt)
    validate(receipt,root)
    return receipt
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",default=".")
    p.add_argument("--commit",required=True)
    p.add_argument("--run-id",required=True)
    p.add_argument("--attempt",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    root=Path(a.repo).resolve()
    receipt=execute(root,a.commit,a.run_id,a.attempt)
    out=Path(a.output)
    if not out.parent.is_dir():stop("receipt output parent missing")
    out.write_bytes(canonical(receipt)+b"\n")
    validate(json.loads(out.read_text()),root)
    print(json.dumps({"status":"SOFTWARE_RUNTIME_RECEIPT_VERIFIED_EXTERNAL_FINALITY_HOLD",
       "receiptSha256":receipt["receiptSha256"],"suiteCount":len(receipt["executions"]),
       "gitCommit":receipt["gitCommit"],"externalFinality":"HOLD"},sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
