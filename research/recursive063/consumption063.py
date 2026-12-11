"""CONVERGENCE-063 — separately retained signed consumption receipts.

The two custodians hold distinct SQLite journals. Verify both originals and
both caller-retained highwaters after restart, and requalify the entire 062
original historical chain. This is NOT an atomic cross-database transaction:
a missing or partial side always produces HOLD, never automatic repair.
"""
import json,re,sqlite3
from pathlib import Path
from compare043 import canonical,hashbytes,digest
from dual062 import qualify as qualify062,Ledger as Ledger062,Hold as Hold062
from enrollment061 import authenticate as auth061,load as load061,public
from remote039 import fetch_pinned
from enrollment037 import Hold as ReadHold

DOMAIN="convergence.dual-consumption/063"
GENESIS_A=hashbytes(b"CONVERGENCE-063/custodian-A-genesis")
GENESIS_B=hashbytes(b"CONVERGENCE-063/custodian-B-genesis")
SHA=re.compile(r"[0-9a-f]{64}\Z")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
class Hold(ValueError):pass

def pin(x):
    if type(x)!=str or SHA.fullmatch(x) is None:raise Hold("063 trusted SHA256 tip required")
    return x

def statement(role,ordinal,nonce,previous,proof062_sha,retained062_tip,
              custodian_key_sha,peer_key_sha):
    if role not in ("A","B") or type(ordinal)!=int or ordinal<1:
        raise Hold("063 invalid role or ordinal")
    if type(nonce)!=str or NONCE.fullmatch(nonce) is None:raise Hold("063 invalid one-use challenge")
    for x in (previous,proof062_sha,retained062_tip,custodian_key_sha,peer_key_sha):pin(x)
    if custodian_key_sha==peer_key_sha:raise Hold("063 duplicate custodian key")
    return {"domain":DOMAIN,"role":role,"ordinal":ordinal,"nonce":nonce,
        "predecessor":previous,"proof062_sha":proof062_sha,
        "retained062_tip":retained062_tip,
        "custodian_key_sha":custodian_key_sha,"peer_key_sha":peer_key_sha,
        "scope":"CONSUME_ONCE_ONLY","execute":False,
        "independent_custody":"UNVERIFIED","external_finality":"HOLD"}

def signed_original(path,sha,expected,pub,key_pin,urls,loopback):
    try:doc,raw=load061(path,sha)
    except (ValueError,OSError) as e:raise Hold("063 signed original missing or changed") from e
    try:auth061(doc,expected,pub,key_pin)
    except (ValueError,KeyError,TypeError) as e:raise Hold("063 signed consumption original invalid") from e
    if type(urls)!=tuple or len(urls)!=4 or urls[0]==urls[2]:
        raise Hold("063 two distinct original URLs required")
    try:
        a=fetch_pinned(urls[0],sha,[urls[1]],loopback)
        b=fetch_pinned(urls[2],sha,[urls[3]],loopback)
    except ReadHold as e:raise Hold("063 original publication unavailable") from e
    if a!=raw or b!=raw:raise Hold("063 competing publication")
    return doc,raw

class Witness:
    """Dedicated one-use receipt ledger. A and B must use different DB paths."""
    def __init__(self,path,role,pub,pub_sha,peer_sha):
        if role not in ("A","B"):raise Hold("063 unknown custodian")
        self.role=role;self.pub=pub;self.key=pin(pub_sha);self.peer=pin(peer_sha)
        if self.key==self.peer:raise Hold("063 duplicate witness identity")
        public(pub,pub_sha)
        p=Path(path)
        if p.is_symlink():raise Hold("063 witness DB symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS consumed(
          ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
          predecessor TEXT NOT NULL,original BLOB NOT NULL,
          commitment TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*x):self.db.close()
    @property
    def genesis(self):return GENESIS_A if self.role=="A" else GENESIS_B
    def audit(self,expected_tip):
        pin(expected_tip)
        tip=self.genesis
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,original,commitment FROM consumed ORDER BY ordinal").fetchall()
        for i,(ordinal,nonce,previous,raw,commit) in enumerate(rows,1):
            if ordinal!=i or previous!=tip or type(raw)!=bytes:
                raise Hold("063 retained witness history broken")
            try:doc=json.loads(raw)
            except (ValueError,UnicodeError) as e:raise Hold("063 retained original malformed") from e
            if type(doc)!=dict or canonical(doc)!=raw:
                raise Hold("063 retained original not canonical")
            st=doc.get("statement")
            if type(st)!=dict:
                raise Hold("063 retained missing signed statement")
            expected=statement(self.role,i,nonce,tip,st["proof062_sha"],
                st["retained062_tip"],self.key,self.peer)
            try:auth061(doc,expected,self.pub,self.key)
            except (ValueError,KeyError,TypeError) as e:
                raise Hold("063 retained witness signature invalid") from e
            if hashbytes(raw+tip.encode())!=commit:
                raise Hold("063 retained witness commitment corrupted")
            tip=commit
        if expected_tip!=tip:raise Hold("063 trusted witness highwater rollback")
        return {"count":len(rows),"tip":tip}
    def consume(self,doc,expected_tip):
        pin(expected_tip)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if type(doc)!=dict or type(doc.get("statement"))!=dict:
                raise Hold("063 canonical signed original required")
            st=doc["statement"]
            if st.get("ordinal")!=state["count"]+1 or st.get("predecessor")!=state["tip"]:
                raise Hold("063 stale or competing one-use predecessor")
            expected=statement(self.role,st["ordinal"],st["nonce"],state["tip"],
                st["proof062_sha"],st["retained062_tip"],self.key,self.peer)
            try:auth061(doc,expected,self.pub,self.key)
            except (ValueError,KeyError,TypeError) as e:
                raise Hold("063 signed one-use original not authentic") from e
            raw=canonical(doc);commit=hashbytes(raw+state["tip"].encode())
            self.db.execute("INSERT INTO consumed VALUES(?,?,?,?,?)",
                (st["ordinal"],st["nonce"],state["tip"],raw,commit))
            self.db.execute("COMMIT")
            return {"role":self.role,"tip":commit,"ordinal":st["ordinal"],"external_finality":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise

def qualify(source062,archive062_path,trusted062_tip,
            db_a,db_b,trusted_a_tip,trusted_b_tip,
            receipt_a_path,receipt_a_sha,urls_a,
            receipt_b_path,receipt_b_sha,urls_b,
            ordinal,nonce,previous_a,previous_b,loopback_test=False):
    if type(source062)!=dict or "loopback_test" in source062:
        raise Hold("063 exact immutable dual-source inputs required")
    for x in (trusted062_tip,trusted_a_tip,trusted_b_tip,previous_a,previous_b):pin(x)
    if Path(db_a).resolve()==Path(db_b).resolve():
        raise Hold("063 both witness journals use same path")
    try:
        proof=qualify062(**dict(source062,loopback_test=loopback_test))
        with Ledger062(archive062_path,proof["custodian_a_public"],
                       proof["custodian_a_key_sha"],proof["custodian_b_public"],
                       proof["custodian_b_key_sha"]) as archive:
            before=archive.audit(trusted062_tip)
            row=archive.db.execute("SELECT original FROM receipts WHERE ordinal=?",
                (proof["ordinal"],)).fetchone()
        if row is None or row[0]!=canonical(proof):
            raise Hold("063 exact qualified 062 original absent from archive")
        with Ledger062(archive062_path,proof["custodian_a_public"],
                       proof["custodian_a_key_sha"],proof["custodian_b_public"],
                       proof["custodian_b_key_sha"]) as archive:
            if archive.audit(trusted062_tip)!=before:
                raise Hold("063 062 historical tip changed after reopen")
    except (Hold062,KeyError,TypeError,ValueError,OSError,sqlite3.DatabaseError) as e:
        raise Hold("063 complete dual historical source failed: "+str(e)) from e
    if (proof["independent_custody"]!="UNVERIFIED" or
        proof["external_finality"]!="HOLD" or proof["deployment"]!="HOLD"):
        raise Hold("063 unauthorized custody promotion")
    proofsha=hashbytes(canonical(proof))
    expected_a=statement("A",ordinal,nonce,previous_a,proofsha,trusted062_tip,
        proof["custodian_a_key_sha"],proof["custodian_b_key_sha"])
    expected_b=statement("B",ordinal,nonce,previous_b,proofsha,trusted062_tip,
        proof["custodian_b_key_sha"],proof["custodian_a_key_sha"])
    oa,rawa=signed_original(receipt_a_path,receipt_a_sha,expected_a,
        proof["custodian_a_public"],proof["custodian_a_key_sha"],urls_a,loopback_test)
    ob,rawb=signed_original(receipt_b_path,receipt_b_sha,expected_b,
        proof["custodian_b_public"],proof["custodian_b_key_sha"],urls_b,loopback_test)
    with Witness(db_a,"A",proof["custodian_a_public"],proof["custodian_a_key_sha"],
                 proof["custodian_b_key_sha"]) as wa:
        sa=wa.audit(trusted_a_tip)
        rowa=wa.db.execute("SELECT original FROM consumed WHERE ordinal=?",(ordinal,)).fetchone()
    with Witness(db_b,"B",proof["custodian_b_public"],proof["custodian_b_key_sha"],
                 proof["custodian_a_key_sha"]) as wb:
        sb=wb.audit(trusted_b_tip)
        rowb=wb.db.execute("SELECT original FROM consumed WHERE ordinal=?",(ordinal,)).fetchone()
    # Cross-session reading, never admit half-consumed evidence.
    if (sa["count"]!=ordinal or sb["count"]!=ordinal or
        rowa is None or rowb is None or rowa[0]!=rawa or rowb[0]!=rawb):
        raise Hold("063 missing or mismatched dual retained consumption")
    with Witness(db_a,"A",proof["custodian_a_public"],proof["custodian_a_key_sha"],
                 proof["custodian_b_key_sha"]) as wa:
        wa.audit(trusted_a_tip)
    with Witness(db_b,"B",proof["custodian_b_public"],proof["custodian_b_key_sha"],
                 proof["custodian_a_key_sha"]) as wb:
        wb.audit(trusted_b_tip)
    result={"domain":DOMAIN,"status":"DUAL_CONSUMPTION_RECONCILED",
        "ordinal":ordinal,"nonce":nonce,"proof062_sha":proofsha,
        "retained062_tip":trusted062_tip,
        "consumed_a_tip":trusted_a_tip,"consumed_b_tip":trusted_b_tip,
        "receipt_a_sha":receipt_a_sha,"receipt_b_sha":receipt_b_sha,
        "independent_custody":"UNVERIFIED","external_finality":"HOLD","deployment":"HOLD"}
    return {**result,"audit_sha":digest(result)}
