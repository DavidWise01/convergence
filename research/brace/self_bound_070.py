"""SELF-BOUND-070 Julia historical fork. Synthetic Ed25519 witnesses."""
import hashlib,json,math,sqlite3,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def julia(c,z,steps):
    if type(steps)!=int or not 0<=steps<=10000 or any(type(v) not in (int,float) or not math.isfinite(v) for v in [*c,*z]) or len(c)!=2 or len(z)!=2:raise ValueError("invalid Julia parameters")
    a=complex(*z);b=complex(*c)
    for i in range(steps):
        a=a*a+b
        if abs(a)>2:return i+1
    return None
def sign(key,domain,source,tip,highwater,c,z,steps):
    body=dict(domain=domain,source=sha(source),tip=tip,highwater=highwater,c=c,z=z,steps=steps)
    return dict(body=body,sig=key.sign(canon(body)).hex())
def check(r,keys,source):
    b=r["body"]
    if b["domain"] not in keys or b["source"]!=sha(source) or type(b["highwater"])!=int or b["highwater"]<0:raise ValueError("provenance")
    julia(b["c"],b["z"],b["steps"])
    try:keys[b["domain"]].verify(bytes.fromhex(r["sig"]),canon(b))
    except (ValueError,InvalidSignature) as e:raise ValueError("signature") from e
    return b
class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS receipts (seq INTEGER PRIMARY KEY,body TEXT NOT NULL,sig TEXT NOT NULL,prev TEXT NOT NULL,chain TEXT NOT NULL)")
        self.db.commit()
    def close(self):self.db.close()
    def append(self,r,keys,source):
        check(r,keys,source);body=canon(r["body"]).decode()
        if self.db.execute("SELECT 1 FROM receipts WHERE body=? AND sig=?",(body,r["sig"])).fetchone():raise ValueError("duplicate")
        row=self.db.execute("SELECT chain FROM receipts ORDER BY seq DESC LIMIT 1").fetchone()
        prev=row[0] if row else "0"*64
        chain=sha(prev.encode()+b"\x00"+canon(r))
        with self.db:self.db.execute("INSERT INTO receipts(body,sig,prev,chain) VALUES(?,?,?,?)",(body,r["sig"],prev,chain))
        return chain
    def pin(self):
        rows=self.db.execute("SELECT chain FROM receipts ORDER BY seq").fetchall()
        return len(rows),rows[-1][0] if rows else "0"*64
    def reconcile(self,keys,source,pin=None):
        rows=self.db.execute("SELECT body,sig,prev,chain FROM receipts ORDER BY seq").fetchall()
        prev="0"*64;claims=[]
        for body,sig,old,chain in rows:
            r=dict(body=json.loads(body),sig=sig);claim=check(r,keys,source)
            if old!=prev or chain!=sha(prev.encode()+b"\x00"+canon(r)):raise ValueError("chain")
            prev=chain;claims.append(claim)
        if pin is not None and (len(rows),prev)!=pin:return "HOLD_PIN_MISMATCH"
        domains={x["domain"]:x for x in claims}
        if len(domains)<2:return "HOLD_MISSING_WITNESS"
        if len({(x["tip"],x["highwater"]) for x in domains.values()})>1:return "HOLD_CONFLICT"
        return "MATCH_SIGNED_HISTORY"
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/"ledger.db");self.l=Ledger(self.path)
        self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.keys={"A":self.a.public_key(),"B":self.b.public_key()};self.source=b"original"
    def tearDown(self):self.l.close();self.tmp.cleanup()
    def r(self,who="A",tip="t",high=7,c=None,z=None,steps=20):
        return sign(self.a if who=="A" else self.b,who,self.source,tip,high,c if c is not None else [-.4,.6],z if z is not None else [0.,0.],steps)
    def both(self,b=None):
        self.l.append(self.r(),self.keys,self.source);self.l.append(b or self.r("B"),self.keys,self.source)
    def test_01_zero(self):self.assertIsNone(julia([0,0],[0,0],50))
    def test_02_escape(self):self.assertEqual(julia([3,0],[0,0],50),1)
    def test_03_zero_steps(self):self.assertIsNone(julia([3,0],[0,0],0))
    def test_04_nan(self):
        with self.assertRaises(ValueError):julia([float("nan"),0],[0,0],5)
    def test_05_limit(self):
        with self.assertRaises(ValueError):julia([0,0],[0,0],10001)
    def test_06_bool(self):
        with self.assertRaises(ValueError):julia([0,0],[0,0],True)
    def test_07_match(self):
        self.both();self.assertEqual(self.l.reconcile(self.keys,self.source),"MATCH_SIGNED_HISTORY")
    def test_08_different_trajectory(self):
        self.both(self.r("B",c=[3,0]));self.assertEqual(self.l.reconcile(self.keys,self.source),"MATCH_SIGNED_HISTORY")
    def test_09_same_trajectory_conflict(self):
        self.both(self.r("B",tip="fork"));self.assertEqual(self.l.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_10_highwater(self):
        self.both(self.r("B",high=8));self.assertEqual(self.l.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_11_missing(self):
        self.l.append(self.r(),self.keys,self.source);self.assertEqual(self.l.reconcile(self.keys,self.source),"HOLD_MISSING_WITNESS")
    def test_12_duplicate(self):
        r=self.r();self.l.append(r,self.keys,self.source)
        with self.assertRaises(ValueError):self.l.append(r,self.keys,self.source)
    def test_13_forgery(self):
        r=self.r();r["body"]["tip"]="forged"
        with self.assertRaises(ValueError):self.l.append(r,self.keys,self.source)
    def test_14_source(self):
        with self.assertRaises(ValueError):self.l.append(self.r(),self.keys,b"altered")
    def test_15_key(self):
        with self.assertRaises(ValueError):self.l.append(self.r(),{"A":self.b.public_key()},self.source)
    def test_16_negative(self):
        with self.assertRaises(ValueError):self.l.append(self.r(high=-1),self.keys,self.source)
    def test_17_restart(self):
        self.both();pin=self.l.pin();self.l.close();self.l=Ledger(self.path)
        self.assertEqual(self.l.reconcile(self.keys,self.source,pin),"MATCH_SIGNED_HISTORY")
    def test_18_conflict_retained(self):
        self.both(self.r("B",tip="fork"));self.l.close();self.l=Ledger(self.path)
        self.assertEqual(self.l.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_19_truncation(self):
        self.both();pin=self.l.pin()
        with self.l.db:self.l.db.execute("DELETE FROM receipts WHERE seq=2")
        self.assertEqual(self.l.reconcile(self.keys,self.source,pin),"HOLD_PIN_MISMATCH")
    def test_20_tamper(self):
        self.both()
        with self.l.db:self.l.db.execute("UPDATE receipts SET chain=? WHERE seq=1",("f"*64,))
        with self.assertRaises(ValueError):self.l.reconcile(self.keys,self.source)
if __name__=="__main__":unittest.main()
