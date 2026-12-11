"""CONVERGENCE-067 — issuer-enrolled dual anchors and persistent highwater.

No production signing. The read-only qualifier reexecutes 066 originals,
then requires two separately signed issuer enrollments pinned by caller
SHA256 and exact network bytes. An append-only WAL/FULL ledger verifies
retained original issuer signatures on each reopen. Locally distinct keys
and publication URLs are not independent organizational custody.
"""
import json,re,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from enrollment061 import authenticate as auth,load,public
from remote039 import fetch_pinned
from enrollment037 import Hold as ReadHold
from anchor066 import qualify as qualify066,Hold as Hold066
DOMAIN="convergence.issuer-enrolled-anchor/067"
ENROLL="convergence.anchor-issuer-enrollment/067"
GENESIS=hashbytes(b"CONVERGENCE-067/issuer-highwater-genesis")
HEX=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(v):
    if type(v)!=str or HEX.fullmatch(v) is None:raise Hold("067 caller-trusted SHA256 required")
    return v

def statement(role,nonce,issuer_pin,anchor_pin,anchor_sha,peer_issuer_pin):
    if role not in ("A","B"):raise Hold("067 enrollment role invalid")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("067 enrollment nonce invalid")
    for value in (issuer_pin,anchor_pin,anchor_sha,peer_issuer_pin):pin(value)
    if len({issuer_pin,anchor_pin,peer_issuer_pin})!=3:
        raise Hold("067 issuer keys cannot share trust roles")
    return {"domain":ENROLL,"role":role,"nonce":nonce,"issuer_pin":issuer_pin,
            "anchor_pin":anchor_pin,"anchor_sha":anchor_sha,
            "peer_issuer_pin":peer_issuer_pin,"scope":"ENROLL_ANCHOR_ONLY",
            "execute":False,"independent_custody":"UNVERIFIED"}

def original(enrolled,expected,loopback):
    if type(enrolled)!=dict or set(enrolled)!={"path","sha","pub","pin","nonce","urls"}:
        raise Hold("067 complete pinned issuer enrollment required")
    try:
        doc,raw=load(enrolled["path"],enrolled["sha"])
        auth(doc,expected,enrolled["pub"],enrolled["pin"])
    except (ValueError,TypeError,KeyError,OSError) as exc:
        raise Hold("067 original issuer enrollment invalid: "+str(exc)) from exc
    urls=enrolled["urls"]
    if type(urls) not in (tuple,list) or len(urls)!=4 or urls[0]==urls[2]:
        raise Hold("067 two distinct issuer publication URLs required")
    try:
        a=fetch_pinned(urls[0],enrolled["sha"],[urls[1]],loopback)
        b=fetch_pinned(urls[2],enrolled["sha"],[urls[3]],loopback)
    except ReadHold as exc:raise Hold("067 issuer publication missing") from exc
    if a!=raw or b!=raw:raise Hold("067 issuer publication competing bytes")
    return doc

def qualify(source066,issuer_a,issuer_b,ordinal,nonce,previous,
            loopback_test=False):
    if type(source066)!=dict or "loopback_test" in source066:
        raise Hold("067 immutable original 066 inputs required")
    if type(ordinal)!=int or ordinal<1 or type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("067 invalid successor")
    pin(previous)
    try:prior=qualify066(**dict(source066,loopback_test=loopback_test))
    except (Hold066,ValueError,TypeError,KeyError,OSError) as exc:
        raise Hold("067 original signed dual anchors failed: "+str(exc)) from exc
    if type(issuer_a)!=dict or type(issuer_b)!=dict:
        raise Hold("067 both enrolled issuers required")
    anchors=(source066["anchor_a"],source066["anchor_b"])
    pins={issuer_a.get("pin"),issuer_b.get("pin"),anchors[0]["pin"],anchors[1]["pin"],
          anchors[0]["source_pin"],anchors[1]["source_pin"]}
    if len(pins)!=6:raise Hold("067 issuer and custody key roles not distinct")
    result_docs=[]
    for role,issuer,peer,anchor,anchor_sha in (
        ("A",issuer_a,issuer_b,anchors[0],prior["anchor_a_sha"]),
        ("B",issuer_b,issuer_a,anchors[1],prior["anchor_b_sha"])):
        st=statement(role,issuer["nonce"],issuer["pin"],anchor["pin"],anchor_sha,peer["pin"])
        result_docs.append(original(issuer,st,loopback_test))
    if prior["independent_custody"]!="UNVERIFIED" or prior["external_finality"]!="HOLD":
        raise Hold("067 unauthorized prior status promotion")
    return {"domain":DOMAIN,"status":"DUAL_ISSUER_ENROLLMENTS_MATCHED",
        "ordinal":ordinal,"nonce":nonce,"predecessor":previous,
        "proof066_sha":hashbytes(canonical(prior)),
        "anchor_a_sha":prior["anchor_a_sha"],"anchor_b_sha":prior["anchor_b_sha"],
        "issuer_a_original":result_docs[0],"issuer_b_original":result_docs[1],
        "issuer_a_pin":issuer_a["pin"],"issuer_b_pin":issuer_b["pin"],
        "issuer_a_pub":issuer_a["pub"],"issuer_b_pub":issuer_b["pub"],
        "enrollment_a_sha":issuer_a["sha"],"enrollment_b_sha":issuer_b["sha"],
        "anchor_a_pin":anchors[0]["pin"],"anchor_b_pin":anchors[1]["pin"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD",
        "deployment":"HOLD","independent_administration_proven":False}

class Ledger:
    def __init__(self,path,pub_a,pin_a,pub_b,pin_b):
        self.puba=pub_a;self.pubb=pub_b;self.pina=pin(pin_a);self.pinb=pin(pin_b)
        public(pub_a,self.pina);public(pub_b,self.pinb)
        if self.pina==self.pinb:raise Hold("067 duplicate issuer keys")
        p=Path(path)
        if p.is_symlink():raise Hold("067 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
            ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
            predecessor TEXT NOT NULL,original BLOB NOT NULL,
            commitment TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def validate(self,doc,n,nonce,tip):
        if type(doc)!=dict or set(doc)!={"domain","status","ordinal","nonce","predecessor",
                "proof066_sha","anchor_a_sha","anchor_b_sha",
                "issuer_a_original","issuer_b_original","issuer_a_pin","issuer_b_pin",
                "issuer_a_pub","issuer_b_pub","enrollment_a_sha","enrollment_b_sha",
                "anchor_a_pin","anchor_b_pin","independent_custody","external_finality",
                "deployment","independent_administration_proven"}:
            raise Hold("067 retained receipt schema changed")
        if (doc["domain"]!=DOMAIN or doc["status"]!="DUAL_ISSUER_ENROLLMENTS_MATCHED" or
            doc["ordinal"]!=n or doc["nonce"]!=nonce or doc["predecessor"]!=tip or
            doc["issuer_a_pin"]!=self.pina or doc["issuer_b_pin"]!=self.pinb or
            doc["issuer_a_pub"]!=self.puba or doc["issuer_b_pub"]!=self.pubb or
            doc["independent_custody"]!="UNVERIFIED" or doc["external_finality"]!="HOLD" or
            doc["deployment"]!="HOLD" or doc["independent_administration_proven"] is not False):
            raise Hold("067 retained issuer or highwater authority changed")
        for role,pub,key,peer in (
            ("a",self.puba,self.pina,self.pinb),("b",self.pubb,self.pinb,self.pina)):
            original=doc["issuer_"+role+"_original"]
            enrolled_sha=doc["enrollment_"+role+"_sha"]
            if hashbytes(canonical(original))!=pin(enrolled_sha):
                raise Hold("067 retained issuer original bytes changed")
            st=original["statement"]
            expected=statement(role.upper(),st["nonce"],key,doc["anchor_"+role+"_pin"],
                               doc["anchor_"+role+"_sha"],peer)
            try:auth(original,expected,pub,key)
            except (ValueError,KeyError,TypeError) as exc:
                raise Hold("067 retained original issuer signature invalid") from exc
    def audit(self,expected_tip):
        pin(expected_tip)
        tip=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for n,(ordinal,nonce,previous,raw,commitment) in enumerate(rows,1):
            if ordinal!=n or previous!=tip or type(raw)!=bytes:
                raise Hold("067 retained ancestry discontinuity")
            try:doc=json.loads(raw)
            except (ValueError,UnicodeError) as exc:raise Hold("067 retained original unreadable") from exc
            if canonical(doc)!=raw:raise Hold("067 retained original not canonical")
            self.validate(doc,n,nonce,tip)
            if hashbytes(raw+tip.encode())!=commitment:raise Hold("067 commitment altered")
            tip=commitment
        if tip!=expected_tip:raise Hold("067 caller-pinned highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if type(proof)!=dict or proof.get("ordinal")!=state["count"]+1 or proof.get("predecessor")!=state["tip"]:
                raise Hold("067 stale or competing successor")
            self.validate(proof,state["count"]+1,proof["nonce"],state["tip"])
            raw=canonical(proof);newtip=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (proof["ordinal"],proof["nonce"],state["tip"],raw,newtip))
            self.db.execute("COMMIT")
            return {"status":"ISSUER_HIGHWATER_RETAINED","tip":newtip,"ordinal":proof["ordinal"],
                    "external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
