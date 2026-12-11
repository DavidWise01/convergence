"""CONVERGENCE-062 — dual enrolled original checkpoints and one-use succession.

Both 061 verifiers independently requalify the full 060→047 signed history
and exact remote original bytes. Retained records carry both original 061
checkpoint signatures, not just a synthetic PASS verdict. No signing keys
are generated or used here. Independence of governance remains UNVERIFIED.
"""
import json,re,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from enrollment061 import (qualify as qualify061,Hold as Hold061,load as load061,
                           checkpoint as statement061,authenticate as auth061)
from custody060 import Ledger as Ledger060
DOMAIN="convergence.dual-custody-succession/062"
GENESIS=hashbytes(b"CONVERGENCE-062/dual-custody-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass
def pin(v):
    if type(v)!=str or HEX.fullmatch(v) is None:raise Hold("062 exact trusted highwater required")
    return v
def immutable_keys(a,b):
    for k in ("inputs060","archive060_path","trusted060_tip"):
        if k not in a or k not in b or a[k]!=b[k]:
            raise Hold("062 competing upstream signed original or source highwater")
    keys=(a["authority_pin"],a["custodian_pin"],b["authority_pin"],b["custodian_pin"],
          a["inputs060"]["custodian_pin"])
    if len(set(keys))!=5:raise Hold("062 five distinct key fingerprints required")
    if a["authority_domain"]==b["authority_domain"] or a["custodian_domain"]==b["custodian_domain"]:
        raise Hold("062 authority domains must be differently identified")

def original_checkpoint(a,proof):
    doc,raw=load061(a["checkpoint_path"],a["checkpoint_sha"])
    s=statement061(a["ordinal"],a["nonce"],proof["proof060_sha"],
        proof["trusted060_tip"],proof["enrollment_sha"],a["custodian_pin"],proof["original060_sha"])
    receipt=auth061(doc,s,a["custodian_pub"],a["custodian_pin"])
    if receipt!=proof["checkpoint_receipt_sha"]:
        raise Hold("062 signed checkpoint receipt substituted")
    return doc

def qualify(source_a,source_b,ordinal,nonce,predecessor,loopback_test=False):
    if type(source_a)!=dict or type(source_b)!=dict or "loopback_test" in source_a or "loopback_test" in source_b:
        raise Hold("062 immutable source arguments required")
    if type(ordinal)!=int or ordinal<1 or type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("062 invalid successor challenge")
    pin(predecessor)
    immutable_keys(source_a,source_b)
    try:
        a=qualify061(**dict(source_a,loopback_test=loopback_test))
        b=qualify061(**dict(source_b,loopback_test=loopback_test))
        oa=original_checkpoint(source_a,a)
        ob=original_checkpoint(source_b,b)
    except (Hold061,KeyError,ValueError,TypeError,OSError) as e:
        raise Hold("062 original signed custodian evidence failed: "+str(e)) from e
    if (a["trusted060_tip"]!=b["trusted060_tip"] or
        a["proof060_sha"]!=b["proof060_sha"] or
        a["original060_sha"]!=b["original060_sha"] or
        a["checkpoint_sha"]==b["checkpoint_sha"] or
        a["independent_custody"]!="UNVERIFIED" or b["independent_custody"]!="UNVERIFIED" or
        a["external_finality"]!="HOLD" or b["external_finality"]!="HOLD"):
        raise Hold("062 competing or promoted custodian history")
    return {"domain":DOMAIN,"status":"DUAL_ORIGINALS_RECONCILED",
        "ordinal":ordinal,"nonce":nonce,"predecessor":predecessor,
        "retained060_tip":a["trusted060_tip"],"proof060_sha":a["proof060_sha"],
        "original060_sha":a["original060_sha"],
        "checkpoint_a_sha":a["checkpoint_sha"],"checkpoint_b_sha":b["checkpoint_sha"],
        "checkpoint_a_original":oa,"checkpoint_b_original":ob,
        "enrollment_a_sha":a["enrollment_sha"],"enrollment_b_sha":b["enrollment_sha"],
        "custodian_a_public":source_a["custodian_pub"],
        "custodian_b_public":source_b["custodian_pub"],
        "custodian_a_key_sha":source_a["custodian_pin"],
        "custodian_b_key_sha":source_b["custodian_pin"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}

class Ledger:
    """Append-only SQLite ledger; expected tip must come from outside this DB."""
    def __init__(self,path,pub_a,pin_a,pub_b,pin_b):
        self.a=pub_a;self.b=pub_b;self.pa=pin(pin_a);self.pb=pin(pin_b)
        if self.pa==self.pb:raise Hold("062 duplicate enrolled custodian")
        from enrollment061 import public
        public(pub_a,self.pa);public(pub_b,self.pb)
        p=Path(path)
        if p.is_symlink():raise Hold("062 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
          ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*e):self.db.close()
    def validate(self,p,ordinal,nonce,previous):
        if type(p)!=dict or set(p)!={"domain","status","ordinal","nonce","predecessor",
                "retained060_tip","proof060_sha","original060_sha",
                "checkpoint_a_sha","checkpoint_b_sha","checkpoint_a_original",
                "checkpoint_b_original","enrollment_a_sha","enrollment_b_sha",
                "custodian_a_public","custodian_b_public","custodian_a_key_sha",
                "custodian_b_key_sha","independent_custody","external_finality","deployment"}:
            raise Hold("062 retained canonical proof schema invalid")
        if (p["domain"]!=DOMAIN or p["status"]!="DUAL_ORIGINALS_RECONCILED" or
            p["ordinal"]!=ordinal or p["nonce"]!=nonce or p["predecessor"]!=previous or
            p["custodian_a_public"]!=self.a or p["custodian_b_public"]!=self.b or
            p["custodian_a_key_sha"]!=self.pa or p["custodian_b_key_sha"]!=self.pb or
            p["checkpoint_a_sha"]==p["checkpoint_b_sha"] or
            p["independent_custody"]!="UNVERIFIED" or
            p["external_finality"]!="HOLD" or p["deployment"]!="HOLD"):
            raise Hold("062 retained custodian proof or ancestry changed")
        for suffix,pub,key in (("a",self.a,self.pa),("b",self.b,self.pb)):
            orig=p["checkpoint_"+suffix+"_original"]
            sha=p["checkpoint_"+suffix+"_sha"]
            if hashbytes(canonical(orig))!=pin(sha):
                raise Hold("062 retained original checkpoint bytes altered")
            stmt=statement061(
                orig["statement"]["ordinal"],orig["statement"]["nonce"],
                p["proof060_sha"],p["retained060_tip"],p["enrollment_"+suffix+"_sha"],
                key,p["original060_sha"])
            auth061(orig,stmt,pub,key)
    def audit(self,expected_tip):
        pin(expected_tip)
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("062 retained succession discontinuity")
            try:p=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("062 retained record unreadable") from e
            if canonical(p)!=raw:raise Hold("062 noncanonical historical record")
            self.validate(p,i,nonce,tip)
            if hashbytes(raw+tip.encode())!=commitment:
                raise Hold("062 retained commitment mutated")
            tip=commitment
        if tip!=expected_tip:raise Hold("062 externally pinned highwater rollback or fork")
        return {"count":len(rows),"tip":tip,"external_finality":"HOLD"}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if type(proof)!=dict or proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("062 stale or competing predecessor")
            self.validate(proof,state["count"]+1,proof["nonce"],state["tip"])
            raw=canonical(proof);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (proof["ordinal"],proof["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"status":"DUAL_SUCCESSION_RETAINED","ordinal":proof["ordinal"],
                "tip":commit,"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
