"""CONVERGENCE-042 — exact cross-process replay of bounded 041 evaluation.

Fixed Python worker only, no shell, no arbitrary code or deployment.
All outputs including mismatches are retained as local rejection evidence.
"""
import json,os,sqlite3,subprocess,sys,tempfile
from pathlib import Path
from controller040 import Controller
from evaluation041 import evaluate,canonical,digest,sha,Hold,read_pinned

DOMAIN="convergence.cross-process-differential/042"
GENESIS=sha(b"CONVERGENCE-042/ledger-genesis")

def snapshot(controller,proposal_id):
    if type(controller)!=Controller:raise Hold("042 controller type invalid")
    p=[x for x in controller.proposals if x.get("id")==proposal_id]
    h=[x for x in controller.history if x.get("proposal_id")==proposal_id]
    if len(p)!=1 or len(h)!=1:raise Hold("042 accepted plan absent")
    if h[0].get("receipt_sha")!=digest({k:v for k,v in h[0].items() if k!="receipt_sha"}):
        raise Hold("042 accepted plan digest changed")
    return {"domain":DOMAIN,"baseline_sha":controller.baseline_sha,
            "epoch":controller.epoch,"proposal":p[0],"receipt":h[0]}

def from_snapshot(data):
    if type(data)!=dict or set(data)!={"domain","baseline_sha","epoch","proposal","receipt"} or data["domain"]!=DOMAIN:
        raise Hold("042 snapshot schema invalid")
    if type(data["epoch"])!=int or data["epoch"]<1 or type(data["proposal"])!=dict or type(data["receipt"])!=dict:
        raise Hold("042 invalid snapshot contents")
    p=data["proposal"];h=data["receipt"]
    if (p.get("status")!="ACCEPTED_AS_PLAN" or
        p.get("id")!=h.get("proposal_id") or
        p.get("epoch_candidate")!=h.get("epoch") or
        h.get("epoch")>data["epoch"] or
        p.get("parent")!=data["baseline_sha"]):
        raise Hold("042 inconsistent accepted plan")
    if h.get("receipt_sha")!=digest({k:v for k,v in h.items() if k!="receipt_sha"}):
        raise Hold("042 accepted plan receipt changed")
    controller=Controller(data["baseline_sha"])
    controller.epoch=data["epoch"];controller.proposals=[p];controller.history=[h]
    return controller,p["id"]

def replay_worker(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,threshold):
    snap=read_pinned(snapshot_file,snapshot_sha)
    controller,pid=from_snapshot(snap)
    return evaluate(controller,pid,baseline,candidate,cases,cases_sha,threshold)

def process(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,threshold=1,timeout=10):
    if type(timeout)!=int or not 1<=timeout<=30:raise Hold("042 invalid process timeout")
    if type(threshold)!=int or not 0<=threshold<=64:raise Hold("042 invalid gain threshold")
    cmd=[sys.executable,str(Path(__file__).with_name("worker042.py")),
         str(snapshot_file),snapshot_sha,str(baseline),str(candidate),str(cases),
         cases_sha,str(threshold)]
    try:
        proc=subprocess.run(cmd,capture_output=True,timeout=timeout,check=False)
    except (OSError,subprocess.TimeoutExpired) as exc:
        return {"ok":False,"reason":"PROCESS_INTERRUPTED_OR_UNAVAILABLE"}
    if proc.returncode!=0 or len(proc.stdout)>100000:
        return {"ok":False,"reason":"WORKER_REJECTED_OR_FAILED"}
    try:
        record=json.loads(proc.stdout)
    except (ValueError,UnicodeError):
        return {"ok":False,"reason":"WORKER_OUTPUT_INVALID"}
    if type(record)!=dict or canonical(record)!=proc.stdout or record.get("evidence_sha")!=digest({k:v for k,v in record.items() if k!="evidence_sha"}):
        return {"ok":False,"reason":"WORKER_EVIDENCE_MISMATCH"}
    return {"ok":True,"report":record}

def reproduce(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,
              threshold=1,timeout=10):
    # Parent's own evaluation is a third check. Worker A and B are real
    # separate processes, each reopening pinned fixtures.
    primary=replay_worker(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,threshold)
    one=process(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,threshold,timeout)
    two=process(snapshot_file,snapshot_sha,baseline,candidate,cases,cases_sha,threshold,timeout)
    checks=[one,two]
    matching=all(x["ok"] and x["report"]==primary for x in checks)
    evidence={"domain":DOMAIN,"source_evidence_sha":primary["evidence_sha"],
              "snapshot_sha":snapshot_sha,"worker_results":[
                  {"ok":x["ok"],"digest":x["report"]["evidence_sha"] if x["ok"] else None,
                   "reason":None if x["ok"] else x["reason"]}
                  for x in checks],
              "matching":matching,"qualified":matching and primary["qualified"],
              "execution":"NOT_EXECUTED","deployment":"HOLD"}
    return {**evidence,"receipt_sha":digest(evidence)}

class Archive:
    def __init__(self,path):
        path=Path(path)
        if path.is_symlink():raise Hold("042 archive symlink")
        self.db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
            ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
            predecessor TEXT NOT NULL,record BLOB NOT NULL,commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def audit(self,expected_tip=None):
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,record,commitment FROM receipts ORDER BY ordinal").fetchall()
        for idx,(ordinal,nonce,prev,blob,commit) in enumerate(rows,1):
            if ordinal!=idx or prev!=tip or type(blob)!=bytes:raise Hold("042 archive predecessor discontinuity")
            try:entry=json.loads(blob)
            except (ValueError,UnicodeError) as exc:raise Hold("042 invalid retained receipt") from exc
            if canonical(entry)!=blob or entry.get("domain")!=DOMAIN or entry.get("receipt_sha")!=digest({k:v for k,v in entry.items() if k!="receipt_sha"}) or sha(blob+tip.encode())!=commit:
                raise Hold("042 archive receipt corrupted")
            tip=commit
        if expected_tip is not None and expected_tip!=tip:raise Hold("042 archive highwater rollback")
        return {"count":len(rows),"tip":tip}
    def retain(self,nonce,receipt,expected_tip):
        if type(nonce)!=str or not 16<=len(nonce)<=128 or not all(x.isalnum() or x in "_-" for x in nonce):
            raise Hold("042 invalid nonce")
        if type(receipt)!=dict or receipt.get("domain")!=DOMAIN or receipt.get("receipt_sha")!=digest({k:v for k,v in receipt.items() if k!="receipt_sha"}):
            raise Hold("042 evidence not exact")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("042 consumed challenge replay")
            blob=canonical(receipt);commit=sha(blob+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",(
                state["count"]+1,nonce,state["tip"],blob,commit))
            self.db.execute("COMMIT")
            return {"ordinal":state["count"]+1,"tip":commit,
                    "qualified":receipt["qualified"],
                    "execution":"NOT_EXECUTED","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
