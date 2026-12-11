"""CONVERGENCE-068 — issuer-signed external snapshot readback and succession.

Each enrolled 067 issuer signs the exact retained 067 highwater, historical
receipt digest and a role-specific monotonic snapshot predecessor. Both
original bytes must be pinned and reread from declared published sources.
All snapshot admission is fail-closed. Locally controlled issuers do not
prove independent organizational custody or external finality.
"""
import json,re,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from enrollment061 import load as load061,authenticate as authenticate061,public as public061
from remote039 import fetch_pinned
from enrollment037 import Hold as ReadHold
from issuer067 import qualify as qualify067,Ledger as Ledger067,Hold as Hold067

DOMAIN="convergence.issuer-external-readback/068"
GENESIS=hashbytes(b"CONVERGENCE-068/external-snapshot-genesis")
SNAPSHOT_GENESIS_A=hashbytes(b"CONVERGENCE-068/issuer-A-snapshot-genesis")
SNAPSHOT_GENESIS_B=hashbytes(b"CONVERGENCE-068/issuer-B-snapshot-genesis")
SHA=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(v):
    if type(v)!=str or SHA.fullmatch(v) is None:raise Hold("068 external SHA256 trust pin required")
    return v

def statement(role,ordinal,nonce,proof067_sha,retained067_tip,
              issuer_pin,peer_issuer_pin,previous_snapshot_sha):
    if role not in ("A","B") or type(ordinal)!=int or ordinal<1:
        raise Hold("068 snapshot identity or ordinal invalid")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("068 invalid snapshot nonce")
    for value in (proof067_sha,retained067_tip,issuer_pin,peer_issuer_pin,previous_snapshot_sha):
        pin(value)
    if issuer_pin==peer_issuer_pin:raise Hold("068 identical issuer keys")
    return {"domain":DOMAIN,"role":role,"ordinal":ordinal,"nonce":nonce,
        "proof067_sha":proof067_sha,"retained067_tip":retained067_tip,
        "issuer_key_sha":issuer_pin,"peer_issuer_key_sha":peer_issuer_pin,
        "previous_snapshot_sha":previous_snapshot_sha,
        "scope":"EXTERNAL_READBACK_ONLY","execute":False,
        "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def original(input_doc,expected,loopback):
    if type(input_doc)!=dict or set(input_doc)!={"path","sha","pub","pin","urls"}:
        raise Hold("068 exact original snapshot input required")
    try:
        doc,raw=load061(input_doc["path"],input_doc["sha"])
        authenticate061(doc,expected,input_doc["pub"],input_doc["pin"])
    except (ValueError,TypeError,KeyError,OSError) as e:
        raise Hold("068 original signed snapshot unavailable or altered: "+str(e)) from e
    urls=input_doc["urls"]
    if type(urls) not in (tuple,list) or len(urls)!=4 or urls[0]==urls[2]:
        raise Hold("068 two distinct original publication URLs required")
    try:
        a=fetch_pinned(urls[0],input_doc["sha"],[urls[1]],loopback)
        b=fetch_pinned(urls[2],input_doc["sha"],[urls[3]],loopback)
    except ReadHold as e:raise Hold("068 signed original remote readback failed") from e
    if a!=raw or b!=raw:raise Hold("068 competing published original")
    return doc

def qualify(source067,archive067_path,trusted067_tip,
            snapshot_a,snapshot_b,ordinal,nonce,previous_a,previous_b,
            loopback_test=False):
    if type(source067)!=dict or "loopback_test" in source067:
        raise Hold("068 exact original 067 inputs required")
    for v in (trusted067_tip,previous_a,previous_b):pin(v)
    if type(ordinal)!=int or ordinal<1 or type(nonce)!=str or NONCE.fullmatch(nonce) is None:
        raise Hold("068 invalid requested snapshot succession")
    try:
        proof=qualify067(**dict(source067,loopback_test=loopback_test))
        with Ledger067(archive067_path,proof["issuer_a_pub"],proof["issuer_a_pin"],
                       proof["issuer_b_pub"],proof["issuer_b_pin"]) as archive:
            retained=archive.audit(trusted067_tip)
            record=archive.db.execute("SELECT original FROM receipts WHERE ordinal=?",
                                       (proof["ordinal"],)).fetchone()
        if record is None or record[0]!=canonical(proof):
            raise Hold("068 original 067 signed receipt absent from retained archive")
        with Ledger067(archive067_path,proof["issuer_a_pub"],proof["issuer_a_pin"],
                       proof["issuer_b_pub"],proof["issuer_b_pin"]) as archive:
            if archive.audit(trusted067_tip)!=retained:
                raise Hold("068 reopened historical 067 highwater changed")
    except (Hold067,KeyError,TypeError,ValueError,OSError,sqlite3.DatabaseError) as e:
        raise Hold("068 complete original 067 highwater failed: "+str(e)) from e
    if (proof["independent_custody"]!="UNVERIFIED" or
        proof["external_finality"]!="HOLD" or proof["deployment"]!="HOLD" or
        proof["independent_administration_proven"] is not False):
        raise Hold("068 illicit original authority promotion")
    if type(snapshot_a)!=dict or type(snapshot_b)!=dict:
        raise Hold("068 both separate original signed snapshots required")
    if (snapshot_a.get("pin")!=proof["issuer_a_pin"] or
        snapshot_b.get("pin")!=proof["issuer_b_pin"] or
        snapshot_a.get("pub")!=proof["issuer_a_pub"] or
        snapshot_b.get("pub")!=proof["issuer_b_pub"]):
        raise Hold("068 substituted enrolled issuer snapshot key")
    proofsha=hashbytes(canonical(proof))
    originals=[]
    for role,source,previous,pin_self,pin_peer in (
        ("A",snapshot_a,previous_a,proof["issuer_a_pin"],proof["issuer_b_pin"]),
        ("B",snapshot_b,previous_b,proof["issuer_b_pin"],proof["issuer_a_pin"])):
        expected=statement(role,ordinal,nonce,proofsha,trusted067_tip,
                           pin_self,pin_peer,previous)
        originals.append(original(source,expected,loopback_test))
    return {"domain":DOMAIN,"status":"DUAL_EXTERNAL_SNAPSHOTS_MATCHED",
        "ordinal":ordinal,"nonce":nonce,"proof067_sha":proofsha,
        "retained067_tip":trusted067_tip,
        "previous_a":previous_a,"previous_b":previous_b,
        "snapshot_a_sha":snapshot_a["sha"],"snapshot_b_sha":snapshot_b["sha"],
        "snapshot_a_original":originals[0],"snapshot_b_original":originals[1],
        "issuer_a_pub":proof["issuer_a_pub"],"issuer_b_pub":proof["issuer_b_pub"],
        "issuer_a_pin":proof["issuer_a_pin"],"issuer_b_pin":proof["issuer_b_pin"],
        "independent_custody":"UNVERIFIED","external_finality":"HOLD",
        "deployment":"HOLD","independent_administration_proven":False}

class Ledger:
    """Single logical receipt ledger; caller pins its tip and each issuer snapshot."""
    FIELDS={"domain","status","ordinal","nonce","proof067_sha","retained067_tip",
            "previous_a","previous_b","snapshot_a_sha","snapshot_b_sha",
            "snapshot_a_original","snapshot_b_original","issuer_a_pub","issuer_b_pub",
            "issuer_a_pin","issuer_b_pin","independent_custody","external_finality",
            "deployment","independent_administration_proven"}
    def __init__(self,path,pub_a,pin_a,pub_b,pin_b):
        self.puba=pub_a;self.pubb=pub_b
        self.pa=pin(pin_a);self.pb=pin(pin_b)
        public061(pub_a,self.pa);public061(pub_b,self.pb)
        if self.pa==self.pb:raise Hold("068 duplicate issuer authorities")
        p=Path(path)
        if p.is_symlink():raise Hold("068 ledger symlink")
        self.db=sqlite3.connect(str(p),timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
            ordinal INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,
            predecessor TEXT NOT NULL,original BLOB NOT NULL,
            commitment TEXT UNIQUE NOT NULL)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    def validate(self,p,ordinal,nonce,prior_a,prior_b):
        if type(p)!=dict or set(p)!=self.FIELDS:raise Hold("068 retained receipt schema invalid")
        if (p["domain"]!=DOMAIN or p["status"]!="DUAL_EXTERNAL_SNAPSHOTS_MATCHED" or
            p["ordinal"]!=ordinal or p["nonce"]!=nonce or
            p["previous_a"]!=prior_a or p["previous_b"]!=prior_b or
            p["issuer_a_pub"]!=self.puba or p["issuer_b_pub"]!=self.pubb or
            p["issuer_a_pin"]!=self.pa or p["issuer_b_pin"]!=self.pb or
            p["independent_custody"]!="UNVERIFIED" or p["external_finality"]!="HOLD" or
            p["deployment"]!="HOLD" or p["independent_administration_proven"] is not False):
            raise Hold("068 authority or predecessor changed")
        for role,pub,key,peer,previous in (
            ("a",self.puba,self.pa,self.pb,prior_a),("b",self.pubb,self.pb,self.pa,prior_b)):
            original=p["snapshot_"+role+"_original"]
            raw=canonical(original)
            if hashbytes(raw)!=pin(p["snapshot_"+role+"_sha"]):
                raise Hold("068 retained original snapshot bytes altered")
            expected=statement(role.upper(),ordinal,nonce,p["proof067_sha"],p["retained067_tip"],
                key,peer,previous)
            try:authenticate061(original,expected,pub,key)
            except (ValueError,KeyError,TypeError) as e:
                raise Hold("068 retained original issuer signature invalid") from e
    def audit(self,expected_tip):
        pin(expected_tip)
        tip=GENESIS;prior_a=SNAPSHOT_GENESIS_A;prior_b=SNAPSHOT_GENESIS_B
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM receipts ORDER BY ordinal").fetchall()
        for n,(ordinal,nonce,previous,raw,commit) in enumerate(rows,1):
            if ordinal!=n or previous!=tip or type(raw)!=bytes:
                raise Hold("068 retained historical ancestry missing")
            try:p=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("068 retained snapshot malformed") from e
            if canonical(p)!=raw:raise Hold("068 retained snapshot noncanonical")
            self.validate(p,n,nonce,prior_a,prior_b)
            if hashbytes(raw+tip.encode())!=commit:raise Hold("068 chained commitment mutated")
            tip=commit
            prior_a=p["snapshot_a_sha"];prior_b=p["snapshot_b_sha"]
        if tip!=expected_tip:raise Hold("068 externally pinned highwater rollback")
        return {"count":len(rows),"tip":tip,"snapshot_a_sha":prior_a,"snapshot_b_sha":prior_b}
    def consume(self,proof,expected_tip):
        pin(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if type(proof)!=dict or proof.get("ordinal")!=state["count"]+1:
                raise Hold("068 stale or competing snapshot ordinal")
            self.validate(proof,state["count"]+1,proof["nonce"],
                          state["snapshot_a_sha"],state["snapshot_b_sha"])
            raw=canonical(proof);sha=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?)",
                (proof["ordinal"],proof["nonce"],state["tip"],raw,sha))
            self.db.execute("COMMIT")
            return {"status":"DUAL_EXTERNAL_SNAPSHOTS_RETAINED","tip":sha,
                "ordinal":proof["ordinal"],"external_finality":"HOLD","deployment":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise
