"""SELF-BOUND-071 Josephson phase fork: synthetic signed custody fixture."""
import hashlib,json,math,sqlite3,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
def enc(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def current(ic,phase):
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in (ic,phase)) or ic<0:raise ValueError("invalid phase")
    return ic*math.sin(phase)
def sign(key,domain,source,tip,highwater,ic,phase):
    body=dict(domain=domain,source=sha(source),tip=tip,highwater=highwater,ic=ic,phase=phase)
    return dict(body=body,sig=key.sign(enc(body)).hex())
def check(r,keys,source):
    b=r["body"]
    if b["domain"] not in keys or b["source"]!=sha(source) or type(b["highwater"])!=int or b["highwater"]<0:raise ValueError("provenance")
    current(b["ic"],b["phase"])
    try:keys[b["domain"]].verify(bytes.fromhex(r["sig"]),enc(b))
    except (InvalidSignature,ValueError) as e:raise ValueError("signature") from e
    return b
class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS receipts(seq INTEGER PRIMARY KEY,body TEXT NOT NULL,sig TEXT NOT NULL,prev TEXT NOT NULL,chain TEXT NOT NULL)")
        self.db.commit()
    def close(self):self.db.close()
    def append(self,r,keys,source):
        check(r,keys,source);body=enc(r["body"]).decode()
        if self.db.execute("SELECT 1 FROM receipts WHERE body=? AND sig=?",(body,r["sig"])).fetchone():raise ValueError("duplicate")
        row=self.db.execute("SELECT chain FROM receipts ORDER BY seq DESC LIMIT 1").fetchone()
        prev=row[0] if row else "0"*64
        chain=sha(prev.encode()+b"\x00"+enc(r))
        with self.db:self.db.execute("INSERT INTO receipts(body,sig,prev,chain) VALUES(?,?,?,?)",(body,r["sig"],prev,chain))
        return chain
    def pin(self):
        rows=self.db.execute("SELECT chain FROM receipts ORDER BY seq").fetchall()
        return len(rows),rows[-1][0] if rows else "0"*64
    def reconcile(self,keys,source,pin=None):
        rows=self.db.execute("SELECT body,sig,prev,chain FROM receipts ORDER BY seq").fetchall()
        prev="0"*64;claims=[]
        for body,sig,old,chain in rows:
            r=dict(body=json.loads(body),sig=sig);b=check(r,keys,source)
            if old!=prev or chain!=sha(prev.encode()+b"\x00"+enc(r)):raise ValueError("chain")
            prev=chain;claims.append(b)
        if pin is not None and (len(rows),prev)!=pin:return "HOLD_PIN_MISMATCH"
        by={b["domain"]:b for b in claims}
        if len(by)<2:return "HOLD_MISSING_WITNESS"
        if len({(b["tip"],b["highwater"]) for b in by.values()})>1:return "HOLD_CONFLICT"
        return "MATCH_SIGNED_HISTORY"
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/"ledger.db");self.l=Ledger(self.path)
        self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.keys={"A":self.a.public_key(),"B":self.b.public_key()};self.source=b"original"
    def tearDown(self):self.l.close();self.tmp.cleanup()
    def r(self,who="A",tip="t",high=7,ic=2.,phase=math.pi/2):
        return sign(self.a if who=="A" else self.b,who,self.source,tip,high,ic,phase)
    def both(self,b=None):
        self.l.append(self.r(),self.keys,self.source);self.l.append(b or self.r("B"),self.keys,self.source)
    def test_01_zero(self):self.assertAlmostEqual(current(2,0),0)
    def test_02_max(self):self.assertAlmostEqual(current(2,math.pi/2),2)
    def test_03_periodic(self):self.assertAlmostEqual(current(2,math.pi/2),current(2,5*math.pi/2))
    def test_04_negative_ic(self):
        with self.assertRaises(ValueError):current(-1,0)
    def test_05_nan(self):
        with self.assertRaises(ValueError):current(2,float("nan"))
    def test_06_bool(self):
        with self.assertRaises(ValueError):current(True,1)
    def test_07_match(self):
        self.both();self.assertEqual(self.l.reconcile(self.keys,self.source),"MATCH_SIGNED_HISTORY")
    def test_08_phase_difference_same_history(self):
        self.both(self.r("B",phase=0));self.assertEqual(self.l.reconcile(self.keys,self.source),"MATCH_SIGNED_HISTORY")
    def test_09_same_phase_conflict(self):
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
    def test_16_negative_highwater(self):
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
