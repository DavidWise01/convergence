"""SELF-BOUND-068: Jacobi bifurcation conservation; synthetic witnesses only."""
import hashlib, json, math, sqlite3, tempfile, unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

def canon(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def rotate(v,angle):
    if len(v)!=2 or any(not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) for x in v) or not math.isfinite(angle): raise ValueError("invalid frame")
    c,s=math.cos(angle),math.sin(angle)
    return [c*v[0]-s*v[1],s*v[0]+c*v[1]]
def reconstruct(v,angle): return rotate(v,-angle)
def distance(a,b): return math.hypot(a[0]-b[0],a[1]-b[1])
def sign(key,domain,source,tip,highwater,angle,observed):
    body={"domain":domain,"source":sha(source),"tip":tip,"highwater":highwater,"angle":angle,"observed":observed}
    return {"body":body,"sig":key.sign(canon(body)).hex()}
def verify_record(record,keys,source):
    b=record["body"]
    if b["domain"] not in keys or b["source"]!=sha(source) or type(b["highwater"]) is not int or b["highwater"]<0: raise ValueError("invalid provenance")
    reconstruct(b["observed"],b["angle"])
    try: keys[b["domain"]].verify(bytes.fromhex(record["sig"]),canon(b))
    except (ValueError,InvalidSignature) as exc: raise ValueError("invalid signature") from exc
    return b
class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS receipts (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, sig TEXT NOT NULL, prev TEXT NOT NULL, chain TEXT NOT NULL)")
        self.db.commit()
    def close(self):self.db.close()
    def append(self,r,keys,source):
        verify_record(r,keys,source)
        body=canon(r["body"]).decode()
        if self.db.execute("SELECT 1 FROM receipts WHERE body=? AND sig=?",(body,r["sig"])).fetchone(): raise ValueError("duplicate receipt")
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
            r={"body":json.loads(body),"sig":sig}
            claim=verify_record(r,keys,source)
            if old!=prev or sha(prev.encode()+b"\x00"+canon(r))!=chain: raise ValueError("chain tampered")
            claims.append(claim);prev=chain
        if pin is not None and (len(rows),prev)!=pin:return "HOLD_PIN_MISMATCH"
        domains={x["domain"]:x for x in claims}
        if len(domains)<2:return "HOLD_MISSING_WITNESS"
        if len({(x["tip"],x["highwater"]) for x in domains.values()})!=1:return "HOLD_CONFLICT"
        vectors=[reconstruct(x["observed"],x["angle"]) for x in domains.values()]
        if any(distance(vectors[0],v)>1e-8 for v in vectors[1:]):return "HOLD_FRAME_DISAGREEMENT"
        return "MATCH_SIGNED_HISTORY_AND_FRAME"
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/"ledger.db")
        self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.keys={"A":self.a.public_key(),"B":self.b.public_key()};self.source=b"original";self.ledger=Ledger(self.path)
    def tearDown(self):self.ledger.close();self.tmp.cleanup()
    def rec(self,who="A",tip="tip",h=7,angle=0.,v=None):
        return sign(self.a if who=="A" else self.b,who,self.source,tip,h,angle,rotate(v or [1.,2.],angle))
    def both(self,b=None):
        self.ledger.append(self.rec(),self.keys,self.source)
        self.ledger.append(b or self.rec("B",angle=math.pi/3),self.keys,self.source)
    def test_01_zero(self):self.assertEqual(rotate([1,2],0),[1,2])
    def test_02_quarter(self):self.assertAlmostEqual(rotate([1,0],math.pi/2)[1],1)
    def test_03_inverse(self):self.assertLess(distance(reconstruct(rotate([2,3],1.3),1.3),[2,3]),1e-12)
    def test_04_norm(self):self.assertAlmostEqual(math.hypot(*rotate([3,4],2)),5)
    def test_05_invalid_vector(self):
        with self.assertRaises(ValueError):rotate([1],0)
    def test_06_invalid_angle(self):
        with self.assertRaises(ValueError):rotate([1,2],float("nan"))
    def test_07_matching(self):
        self.both();self.assertEqual(self.ledger.reconcile(self.keys,self.source),"MATCH_SIGNED_HISTORY_AND_FRAME")
    def test_08_conflict_tip(self):
        self.both(self.rec("B",tip="fork"));self.assertEqual(self.ledger.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_09_conflict_highwater(self):
        self.both(self.rec("B",h=8));self.assertEqual(self.ledger.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_10_frame_disagreement(self):
        self.both(self.rec("B",v=[2.,1.]));self.assertEqual(self.ledger.reconcile(self.keys,self.source),"HOLD_FRAME_DISAGREEMENT")
    def test_11_missing(self):
        self.ledger.append(self.rec(),self.keys,self.source);self.assertEqual(self.ledger.reconcile(self.keys,self.source),"HOLD_MISSING_WITNESS")
    def test_12_duplicate(self):
        r=self.rec();self.ledger.append(r,self.keys,self.source)
        with self.assertRaises(ValueError):self.ledger.append(r,self.keys,self.source)
    def test_13_forgery(self):
        r=self.rec();r["body"]["tip"]="forged"
        with self.assertRaises(ValueError):self.ledger.append(r,self.keys,self.source)
    def test_14_source(self):
        with self.assertRaises(ValueError):self.ledger.append(self.rec(),self.keys,b"changed")
    def test_15_key(self):
        with self.assertRaises(ValueError):self.ledger.append(self.rec(),{"A":self.b.public_key()},self.source)
    def test_16_highwater(self):
        with self.assertRaises(ValueError):self.ledger.append(self.rec(h=-1),self.keys,self.source)
    def test_17_restart(self):
        self.both();pin=self.ledger.pin();self.ledger.close();self.ledger=Ledger(self.path)
        self.assertEqual(self.ledger.reconcile(self.keys,self.source,pin),"MATCH_SIGNED_HISTORY_AND_FRAME")
    def test_18_retained_conflict(self):
        self.both(self.rec("B",tip="fork"));self.ledger.close();self.ledger=Ledger(self.path)
        self.assertEqual(self.ledger.reconcile(self.keys,self.source),"HOLD_CONFLICT")
    def test_19_truncation(self):
        self.both();pin=self.ledger.pin()
        with self.ledger.db:self.ledger.db.execute("DELETE FROM receipts WHERE seq=2")
        self.assertEqual(self.ledger.reconcile(self.keys,self.source,pin),"HOLD_PIN_MISMATCH")
    def test_20_chain_tamper(self):
        self.both()
        with self.ledger.db:self.ledger.db.execute("UPDATE receipts SET chain=? WHERE seq=1",("f"*64,))
        with self.assertRaises(ValueError):self.ledger.reconcile(self.keys,self.source)
if __name__=="__main__":unittest.main()
