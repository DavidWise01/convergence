"""CONVERGENCE-041: bounded, reproducible proposal evaluation and approval.

NO arbitrary candidate code is executed. Baseline and candidate are exact
pinned JSON lookup functions, evaluated against pinned deterministic test cases.
Approval is signed by a separately enrolled operator key supplied at runtime.
Approval authorizes review of a plan, NEVER installation or self-modification.
"""
import hashlib,json,re,sqlite3
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from controller040 import Controller,Hold as BaseHold,canonical as canonical040

DOMAIN="convergence.rsi-evaluation/041"
APPROVAL_DOMAIN="convergence.operator-plan-approval/041"
HEX=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_-]{8,96}\Z")
class Hold(ValueError):pass

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(value):return sha(canonical(value))
def pin(x):
    if type(x)!=str or HEX.fullmatch(x) is None:raise Hold("041 SHA256 pin required")
    return x
def identifier(x):
    if type(x)!=str or ID.fullmatch(x) is None:raise Hold("041 invalid identifier")
    return x

def read_pinned(path,expected,max_size=16384):
    pin(expected);p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>max_size:
        raise Hold("041 unavailable or oversized pinned fixture")
    body=p.read_bytes()
    if sha(body)!=expected:raise Hold("041 fixture bytes differ from pin")
    try:obj=json.loads(body)
    except (ValueError,UnicodeError) as e:raise Hold("041 invalid fixture JSON") from e
    if canonical(obj)!=body:raise Hold("041 noncanonical fixture")
    return obj

def function(doc):
    if type(doc)!=dict or set(doc)!={"schema","outputs"} or doc["schema"]!="convergence.lookup-function/041":
        raise Hold("041 invalid candidate lookup schema")
    output=doc["outputs"]
    if type(output)!=dict or len(output)>64 or any(type(k)!=str or len(k)>64 or type(v)!=int or abs(v)>1000000 for k,v in output.items()):
        raise Hold("041 invalid bounded lookup outputs")
    return output

def cases(doc):
    if type(doc)!=dict or set(doc)!={"schema","cases"} or doc["schema"]!="convergence.test-cases/041":
        raise Hold("041 invalid test suite")
    entries=doc["cases"]
    if type(entries)!=list or not 1<=len(entries)<=64:
        raise Hold("041 test suite size outside bound")
    names=set()
    for c in entries:
        if type(c)!=dict or set(c)!={"name","input","expected","critical"}:
            raise Hold("041 malformed test case")
        identifier(c["name"])
        if c["name"] in names:raise Hold("041 duplicate test identifier")
        names.add(c["name"])
        if type(c["input"])!=str or len(c["input"])>64 or type(c["expected"])!=int or type(c["critical"])!=bool:
            raise Hold("041 invalid test values")
    if not any(c["critical"] for c in entries):
        raise Hold("041 at least one critical control required")
    return entries

def run_lookup(outputs,entries):
    return [{"name":c["name"],"critical":c["critical"],
             "expected":c["expected"],"actual":outputs.get(c["input"]),
             "pass":c["input"] in outputs and outputs[c["input"]]==c["expected"]}
            for c in entries]

def evaluate(controller,proposal_id,baseline_file,candidate_file,cases_file,cases_pin,
             min_noncritical_gain=1):
    """Produce exact deterministic evidence; never mutate Controller or files."""
    identifier(proposal_id);pin(cases_pin)
    if type(min_noncritical_gain)!=int or not 0<=min_noncritical_gain<=64:
        raise Hold("041 invalid gain threshold")
    proposals=[p for p in controller.proposals if p["id"]==proposal_id]
    if len(proposals)!=1 or proposals[0]["status"]!="ACCEPTED_AS_PLAN":
        raise Hold("041 candidate must have accepted 040 plan")
    proposal=proposals[0]
    if proposal["parent"]!=controller.baseline_sha:
        raise Hold("041 original baseline drift")
    matching=[h for h in controller.history if h["proposal_id"]==proposal_id]
    if len(matching)!=1 or matching[0]["execution"]!="NOT_EXECUTED":
        raise Hold("041 original 040 receipt absent")
    original=matching[0]
    if (original.get("receipt_sha")!=digest({k:v for k,v in original.items() if k!="receipt_sha"}) or
        original.get("proposal_id")!=proposal_id or
        original.get("previous_sha")!=controller.baseline_sha or
        original.get("candidate_sha")!=proposal["candidate_sha"] or
        type(original.get("gates"))!=dict or
        set(original["gates"])!={"define_self","fine_self","others_not_self"} or
        any(v is not True for v in original["gates"].values())):
        raise Hold("041 accepted-plan receipt or candidate binding altered")
    baseline=function(read_pinned(baseline_file,controller.baseline_sha))
    candidate=function(read_pinned(candidate_file,proposal["candidate_sha"]))
    entries=cases(read_pinned(cases_file,cases_pin))
    before=run_lookup(baseline,entries)
    after=run_lookup(candidate,entries)
    critical_regression=[b["name"] for b,a in zip(before,after)
                         if b["critical"] and b["pass"] and not a["pass"]]
    critical_failures=[a["name"] for a in after if a["critical"] and not a["pass"]]
    gain=sum(int(a["pass"])-int(b["pass"]) for b,a in zip(before,after) if not b["critical"])
    candidate_wins=(not critical_regression and not critical_failures and
                    gain>=min_noncritical_gain)
    report={"domain":DOMAIN,"proposal_id":proposal_id,
            "accepted_plan_sha":original["receipt_sha"],
            "baseline_sha":controller.baseline_sha,"candidate_sha":proposal["candidate_sha"],
            "tests_sha":cases_pin,"baseline_results":before,"candidate_results":after,
            "critical_regression":critical_regression,"critical_failures":critical_failures,
            "noncritical_gain":gain,"required_gain":min_noncritical_gain,
            "qualified":candidate_wins,"execution":"NOT_EXECUTED",
            "baseline_modified":False,"external_independence":"HOLD"}
    return {**report,"evidence_sha":digest(report)}

def approval_statement(evidence,nonce):
    if type(evidence)!=dict or evidence.get("domain")!=DOMAIN or not evidence.get("qualified"):
        raise Hold("041 rejected candidate cannot be approved")
    identifier(nonce)
    if evidence.get("evidence_sha")!=digest({k:v for k,v in evidence.items() if k!="evidence_sha"}):
        raise Hold("041 evaluation evidence digest mismatch")
    return {"domain":APPROVAL_DOMAIN,"nonce":nonce,"proposal_id":evidence["proposal_id"],
            "evidence_sha":evidence["evidence_sha"],"baseline_sha":evidence["baseline_sha"],
            "candidate_sha":evidence["candidate_sha"],
            "permission":"PLAN_REVIEW_ONLY","execute":False}

def verify_approval(evidence,nonce,public_key_hex,signature_hex,public_key_sha):
    pin(public_key_sha)
    if type(public_key_hex)!=str or len(public_key_hex)!=64:
        raise Hold("041 operator public key malformed")
    try:
        raw=bytes.fromhex(public_key_hex)
    except ValueError as exc:raise Hold("041 operator public key malformed") from exc
    if sha(raw)!=public_key_sha:raise Hold("041 operator enrollment pin mismatch")
    statement=approval_statement(evidence,nonce)
    try:
        if type(signature_hex)!=str or len(signature_hex)!=128:
            raise ValueError("signature")
        sig=bytes.fromhex(signature_hex)
        Ed25519PublicKey.from_public_bytes(raw).verify(sig,canonical(statement))
    except (ValueError,InvalidSignature) as exc:
        raise Hold("041 operator approval signature invalid") from exc
    return statement

GENESIS=sha(b"CONVERGENCE-041/approval-consumption-genesis")
class Evaluations:
    def __init__(self,path):
        p=Path(path)
        if p.is_symlink():raise Hold("041 evaluation registry symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS evaluations(
          ordinal INTEGER PRIMARY KEY,proposal_id TEXT UNIQUE NOT NULL,
          evidence_blob BLOB NOT NULL,previous TEXT NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS approvals(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          evidence_sha TEXT UNIQUE NOT NULL,approval_blob BLOB NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*a):self.db.close()
    def audit(self,expected_tip=None):
        prev=GENESIS
        rows=self.db.execute("SELECT ordinal,proposal_id,evidence_blob,previous,commitment FROM evaluations ORDER BY ordinal").fetchall()
        for i,(ordinal,pid,blob,pred,commit) in enumerate(rows,1):
            if ordinal!=i or pred!=prev or type(blob)!=bytes:
                raise Hold("041 evidence chain discontinuity")
            try:record=json.loads(blob)
            except (ValueError,UnicodeError) as exc:raise Hold("041 evidence record corruption") from exc
            if (canonical(record)!=blob or record.get("proposal_id")!=pid or
                record.get("domain")!=DOMAIN or record.get("evidence_sha")!=
                digest({k:v for k,v in record.items() if k!="evidence_sha"}) or
                sha(blob+prev.encode())!=commit):
                raise Hold("041 evidence commitment corrupted")
            prev=commit
        if expected_tip is not None and pin(expected_tip)!=prev:
            raise Hold("041 evaluation highwater rollback")
        return {"count":len(rows),"tip":prev}
    def retain(self,evidence,expected_tip):
        pin(expected_tip)
        if type(evidence)!=dict or evidence.get("domain")!=DOMAIN or evidence.get("evidence_sha")!=digest({k:v for k,v in evidence.items() if k!="evidence_sha"}):
            raise Hold("041 evidence not exact")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            current=self.audit(expected_tip)
            raw=canonical(evidence)
            commit=sha(raw+current["tip"].encode())
            self.db.execute("INSERT INTO evaluations VALUES(?,?,?,?,?)",(
                current["count"]+1,evidence["proposal_id"],raw,current["tip"],commit))
            self.db.execute("COMMIT")
            return {"ordinal":current["count"]+1,"tip":commit,
                    "qualified":evidence["qualified"],"executed":False}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
    def approve(self,evidence,nonce,public_key_hex,signature_hex,public_key_sha):
        statement=verify_approval(evidence,nonce,public_key_hex,signature_hex,public_key_sha)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row=self.db.execute("SELECT evidence_blob FROM evaluations WHERE proposal_id=?",
                                (evidence["proposal_id"],)).fetchone()
            if row is None or row[0]!=canonical(evidence):
                raise Hold("041 original evaluation not retained")
            ordinal=self.db.execute("SELECT COUNT(*) FROM approvals").fetchone()[0]+1
            ack={"statement":statement,"public_key":public_key_hex,
                 "public_key_sha":public_key_sha,"signature":signature_hex}
            self.db.execute("INSERT INTO approvals VALUES(?,?,?,?)",(
                ordinal,nonce,evidence["evidence_sha"],canonical(ack)))
            self.db.execute("COMMIT")
            return {"status":"SIGNED_REVIEW_APPROVAL_RETAINED","ordinal":ordinal,
                    "approval_sha":digest(ack),"execution":"NOT_EXECUTED",
                    "deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
