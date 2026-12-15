"""SELF-BOUND-073: Jacobi unitary phase reconciliation. Synthetic trust fixtures only."""
import hashlib, json, math, sqlite3, tempfile, unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"), allow_nan=False).encode()
def digest(x):
    return hashlib.sha256(x).hexdigest()
def norm(v):
    if not isinstance(v,list) or not 1 <= len(v) <= 16 or any(
        not isinstance(pair,list) or len(pair)!=2 or any(
            type(x) not in (int,float) or not math.isfinite(x) for x in pair
        ) for pair in v
    ): raise ValueError("invalid complex state")
    z=[complex(*pair) for pair in v]
    n=math.sqrt(sum(abs(x)**2 for x in z))
    if n==0: raise ValueError("zero vector")
    return [x/n for x in z]
def projection(a,b):
    a,b=norm(a),norm(b)
    if len(a)!=len(b): raise ValueError("dimension mismatch")
    return abs(sum(x.conjugate()*y for x,y in zip(a,b)))**2
def rotate_complex(vector,angle):
    if type(angle) not in (float,int) or not math.isfinite(angle): raise ValueError("invalid angle")
    if len(vector)!=2: raise ValueError("2D frame required")
    z=norm(vector)
    # Preserve original complex vector magnitude for authenticated frame comparison.
    a,b=(complex(*x) for x in vector)
    c,t=math.cos(angle),math.sin(angle)
    return [[(c*a-t*b).real,(c*a-t*b).imag],[(t*a+c*b).real,(t*a+c*b).imag]]
def inverse_frame(vector,angle):
    return rotate_complex(vector,-angle)
def frame_distance(a,b):
    x,y=norm(a),norm(b)
    if len(x)!=len(y): raise ValueError("dimension mismatch")
    return math.sqrt(sum(abs(u-v)**2 for u,v in zip(x,y)))
def sign(key,domain,source,tip,highwater,vector,angle=0.):
    body={"domain":domain,"source":digest(source),"tip":tip,"highwater":highwater,"vector":vector,"angle":angle}
    return {"body":body,"sig":key.sign(canonical(body)).hex()}
def check(record,keys,source):
    b=record["body"]; domain=b["domain"]
    if domain not in keys or b["source"]!=digest(source) or not isinstance(b["highwater"],int) or isinstance(b["highwater"],bool) or b["highwater"]<0: raise ValueError("invalid provenance")
    inverse_frame(b["vector"],b["angle"])
    try: keys[domain].verify(bytes.fromhex(record["sig"]),canonical(b))
    except (InvalidSignature,ValueError) as e: raise ValueError("invalid signature") from e
    return b
class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS records (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, sig TEXT NOT NULL, prev TEXT NOT NULL, tip TEXT NOT NULL)")
        self.db.commit()
    def close(self): self.db.close()
    def append(self,r,keys,source):
        check(r,keys,source)
        body=canonical(r["body"]).decode(); sig=r["sig"]
        if self.db.execute("SELECT 1 FROM records WHERE body=? AND sig=?",(body,sig)).fetchone(): raise ValueError("duplicate")
        prev=self.db.execute("SELECT tip FROM records ORDER BY seq DESC LIMIT 1").fetchone()
        prev=prev[0] if prev else "0"*64
        tip=digest(prev.encode()+b"\x00"+canonical(r))
        with self.db: self.db.execute("INSERT INTO records(body,sig,prev,tip) VALUES(?,?,?,?)",(body,sig,prev,tip))
        return tip
    def verify(self,keys,source,pin=None):
        rows=self.db.execute("SELECT body,sig,prev,tip FROM records ORDER BY seq").fetchall()
        prev="0"*64; claims=[]
        for body,sig,old,tip in rows:
            r={"body":json.loads(body),"sig":sig}
            b=check(r,keys,source)
            if old!=prev or digest(prev.encode()+b"\x00"+canonical(r))!=tip: raise ValueError("broken chain")
            claims.append(b); prev=tip
        if pin is not None and (len(rows),prev)!=pin: return "HOLD_PIN_MISMATCH",claims
        by_domain={x["domain"]:x for x in claims}
        if len(by_domain)<2: return "HOLD_MISSING_WITNESS",claims
        if len({(x["tip"],x["highwater"]) for x in by_domain.values()})>1: return "HOLD_CONFLICT",claims
        vectors=[inverse_frame(x["vector"],x["angle"]) for x in by_domain.values()]
        if len(vectors)==2:
            try:
                if frame_distance(*vectors)>1e-8: return "HOLD_FRAME_DISAGREEMENT",claims
            except ValueError: return "HOLD_FRAME",claims
        return "MATCH_SIGNED_HISTORY_AND_FRAME",claims
    def pin(self):
        row=self.db.execute("SELECT COUNT(*), (SELECT tip FROM records ORDER BY seq DESC LIMIT 1) FROM records").fetchone()
        return row[0],row[1] or "0"*64

class Qualification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=str(Path(self.tmp.name)/"w.db")
        self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.keys={"A":self.a.public_key(),"B":self.b.public_key()};self.source=b"original";self.l=Ledger(self.path)
    def tearDown(self): self.l.close();self.tmp.cleanup()
    def r(self,who="A",tip="t",h=5,v=None,angle=0.):
        original=v if v is not None else [[1.,0.],[0.,0.]]
        return sign(self.a if who=="A" else self.b,who,self.source,tip,h,rotate_complex(original,angle),angle)
    def both(self,a=None,b=None):
        self.l.append(a or self.r(),self.keys,self.source)
        self.l.append(b or self.r("B"),self.keys,self.source)
    def test_01_overlap(self): self.assertAlmostEqual(projection([[1,0],[0,0]],[[0,1],[0,0]]),1)
    def test_02_orthogonal(self): self.assertAlmostEqual(projection([[1,0],[0,0]],[[0,0],[1,0]]),0)
    def test_03_scaled(self): self.assertAlmostEqual(projection([[2,0],[0,0]],[[3,0],[0,0]]),1)
    def test_04_zero(self):
        with self.assertRaises(ValueError): norm([[0,0],[0,0]])
    def test_05_nan(self):
        with self.assertRaises(ValueError): norm([[float("nan"),0]])
    def test_06_dimension(self):
        with self.assertRaises(ValueError): projection([[1,0]],[[1,0],[0,0]])
    def test_07_matching(self):
        self.both();self.assertEqual(self.l.verify(self.keys,self.source)[0],"MATCH_SIGNED_HISTORY_AND_FRAME")
    def test_08_orthogonal_same_history(self):
        self.both(b=self.r("B",v=[[0.,0.],[1.,0.]]));self.assertEqual(self.l.verify(self.keys,self.source)[0],"HOLD_FRAME_DISAGREEMENT")
    def test_09_same_vector_conflict(self):
        self.both(b=self.r("B",tip="fork"));status,claims=self.l.verify(self.keys,self.source);self.assertEqual(status,"HOLD_CONFLICT");self.assertEqual(len(claims),2)
    def test_10_highwater_conflict(self):
        self.both(b=self.r("B",h=6));self.assertEqual(self.l.verify(self.keys,self.source)[0],"HOLD_CONFLICT")
    def test_11_missing(self):
        self.l.append(self.r(),self.keys,self.source);self.assertEqual(self.l.verify(self.keys,self.source)[0],"HOLD_MISSING_WITNESS")
    def test_12_duplicate(self):
        r=self.r();self.l.append(r,self.keys,self.source)
        with self.assertRaises(ValueError): self.l.append(r,self.keys,self.source)
    def test_13_forged(self):
        r=self.r();r["body"]["tip"]="forged"
        with self.assertRaises(ValueError): self.l.append(r,self.keys,self.source)
    def test_14_wrong_source(self):
        with self.assertRaises(ValueError): self.l.append(self.r(),self.keys,b"changed")
    def test_15_substituted_key(self):
        with self.assertRaises(ValueError): self.l.append(self.r(),{"A":self.b.public_key()},self.source)
    def test_16_negative_highwater(self):
        with self.assertRaises(ValueError): self.l.append(self.r(h=-1),self.keys,self.source)
    def test_17_restart(self):
        self.both();pin=self.l.pin();self.l.close();self.l=Ledger(self.path)
        self.assertEqual(self.l.verify(self.keys,self.source,pin)[0],"MATCH_SIGNED_HISTORY_AND_FRAME")
    def test_18_retained_conflict(self):
        self.both(b=self.r("B",tip="fork"));self.l.close();self.l=Ledger(self.path)
        self.assertEqual(self.l.verify(self.keys,self.source)[0],"HOLD_CONFLICT")
    def test_19_truncation_pin(self):
        self.both();pin=self.l.pin()
        with self.l.db:self.l.db.execute("DELETE FROM records WHERE seq=2")
        self.assertEqual(self.l.verify(self.keys,self.source,pin)[0],"HOLD_PIN_MISMATCH")
    def test_20_tamper(self):
        self.both()
        with self.l.db:self.l.db.execute("UPDATE records SET tip=? WHERE seq=1",("f"*64,))
        with self.assertRaises(ValueError):self.l.verify(self.keys,self.source)
    def test_21_rotated_agreement(self):
        self.both(b=self.r("B",angle=math.pi/3))
        self.assertEqual(self.l.verify(self.keys,self.source)[0],"MATCH_SIGNED_HISTORY_AND_FRAME")
    def test_22_rotation_preserves_overlap(self):
        a=[[1.,0.],[0.,0.]];b=[[0.,1.],[0.,0.]]
        self.assertAlmostEqual(projection(a,b),projection(rotate_complex(a,.73),rotate_complex(b,.73)))
    def test_23_rotated_conflict(self):
        self.both(b=self.r("B",tip="fork",angle=.9))
        self.assertEqual(self.l.verify(self.keys,self.source)[0],"HOLD_CONFLICT")
    def test_24_tampered_rotation(self):
        r=self.r();r["body"]["angle"]=.2
        with self.assertRaises(ValueError):self.l.append(r,self.keys,self.source)
    def test_25_invalid_rotation(self):
        with self.assertRaises(ValueError):self.l.append(self.r(angle=float("nan")),self.keys,self.source)
if __name__=="__main__":unittest.main()
