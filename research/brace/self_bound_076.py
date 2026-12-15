"""SELF-BOUND-076: Mandelbrot/Julia tunnel, J-hook origin; synthetic custody boundary."""
import hashlib, json, math, unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

PROTOCOL="SELF-BOUND-076/J-HOOK-ORIGIN-1"
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def point(p):
    if not isinstance(p,(tuple,list)) or len(p)!=2 or any(type(v) not in (float,int) or not math.isfinite(v) for v in p):
        raise ValueError("invalid point")
    return complex(*p)
def orbit(c,z,steps):
    c,z=point(c),point(z)
    if type(steps) is not int or steps<0 or steps>10000:raise ValueError("invalid step count")
    for k in range(steps):
        z=z*z+c
        if abs(z)>2:return k+1
    return None
def signature(key,role,body):
    p={"protocol":PROTOCOL,"role":role,"body":body}
    return {"payload":p,"sig":key.sign(canonical(p)).hex()}
def verify(receipt,role,pub):
    p=receipt["payload"]
    if p.get("protocol")!=PROTOCOL or p.get("role")!=role:raise ValueError("wrong signature domain")
    try:pub.verify(bytes.fromhex(receipt["sig"]),canonical(p))
    except (InvalidSignature,ValueError) as exc:raise ValueError("bad signature") from exc
    return p["body"]
class Passage:
    """A deterministic visualization state machine, NOT spacetime physics."""
    EDGES={"MANDELBROT":"JULIA","JULIA":"ER_TUNNEL","ER_TUNNEL":"J_HOOK","J_HOOK":"ORIGIN_0","ORIGIN_0":"MANDELBROT"}
    def __init__(self,source):
        self.source=sha(source);self.state="MANDELBROT";self.history=[self.state];self.trips=0
    def advance(self,c,z,steps):
        orbit(c,z,steps)
        nxt=self.EDGES[self.state]
        self.state=nxt;self.history.append(nxt)
        if nxt=="ORIGIN_0":self.trips+=1
        return nxt
    def traverse(self,c,z,steps):
        return [self.advance(c,z,steps) for _ in range(5)]
class Custody:
    def __init__(self,source,parent,proposer,admitter):
        self.source=sha(source);self.parent=parent;self.proposer=proposer;self.admitter=admitter
        self.proposals={};self.accepted=[]
    def submit(self,receipt):
        b=verify(receipt,"PROPOSAL",self.proposer)
        if b.get("source")!=self.source or b.get("parent")!=self.parent or b.get("successor")==self.parent:raise ValueError("invalid proposal")
        pid=sha(canonical(receipt))
        if pid in self.proposals:raise ValueError("duplicate proposal")
        self.proposals[pid]=receipt
        return pid
    def admit(self,receipt):
        b=verify(receipt,"ADMISSION",self.admitter)
        if b.get("source")!=self.source or b.get("parent")!=self.parent:return "HOLD_STALE_ANCHOR"
        pid=b.get("proposal_digest")
        if pid not in self.proposals:return "HOLD_UNKNOWN_PROPOSAL"
        competitors={r["payload"]["body"]["successor"] for r in self.proposals.values() if r["payload"]["body"]["parent"]==self.parent}
        if len(competitors)>1:return "HOLD_COMPETING_SUCCESSORS"
        successor=self.proposals[pid]["payload"]["body"]["successor"]
        self.parent=successor;self.accepted.append(pid)
        return "ADMITTED"
class Qualification(unittest.TestCase):
    def setUp(self):
        self.source=b"original";self.p=Ed25519PrivateKey.generate();self.a=Ed25519PrivateKey.generate()
        self.t=Passage(self.source);self.c=Custody(self.source,"tip0",self.p.public_key(),self.a.public_key())
    def prop(self,successor="tip1"):
        return signature(self.p,"PROPOSAL",{"source":sha(self.source),"parent":"tip0","successor":successor})
    def admission(self,pid,parent="tip0"):
        return signature(self.a,"ADMISSION",{"source":sha(self.source),"parent":parent,"proposal_digest":pid})
    def test_01_mandelbrot_origin(self):self.assertIsNone(orbit([0,0],[0,0],100))
    def test_02_julia_escape(self):self.assertEqual(orbit([3,0],[0,0],10),1)
    def test_03_nan_refused(self):
        with self.assertRaises(ValueError):point([float("nan"),0])
    def test_04_steps_refused(self):
        with self.assertRaises(ValueError):orbit([0,0],[0,0],10001)
    def test_05_first_edge(self):self.assertEqual(self.t.advance([0,0],[0,0],2),"JULIA")
    def test_06_tunnel_edge(self):
        self.t.advance([0,0],[0,0],1);self.assertEqual(self.t.advance([0,0],[0,0],1),"ER_TUNNEL")
    def test_07_hook_edge(self):
        self.t.advance([0,0],[0,0],1);self.t.advance([0,0],[0,0],1)
        self.assertEqual(self.t.advance([0,0],[0,0],1),"J_HOOK")
    def test_08_return_to_zero(self):
        for _ in range(4):self.t.advance([0,0],[0,0],1)
        self.assertEqual(self.t.state,"ORIGIN_0");self.assertEqual(self.t.trips,1)
    def test_09_zero_reenters_mandelbrot(self):
        self.t.traverse([0,0],[0,0],1);self.assertEqual(self.t.state,"MANDELBROT")
    def test_10_loop_repeat(self):
        for _ in range(3):self.t.traverse([0,0],[0,0],1)
        self.assertEqual(self.t.trips,3);self.assertEqual(self.t.history.count("ORIGIN_0"),3)
    def test_11_no_authority_from_loop(self):
        for _ in range(10):self.t.traverse([0,0],[0,0],1)
        self.assertEqual(self.c.parent,"tip0")
    def test_12_proposal_no_admission(self):
        self.c.submit(self.prop());self.assertEqual(self.c.parent,"tip0")
    def test_13_distinct_admission(self):
        r=self.prop();pid=self.c.submit(r)
        self.assertEqual(self.c.admit(self.admission(pid)),"ADMITTED");self.assertEqual(self.c.parent,"tip1")
    def test_14_forged_proposal(self):
        r=self.prop();r["payload"]["body"]["successor"]="forged"
        with self.assertRaises(ValueError):self.c.submit(r)
    def test_15_wrong_admitter(self):
        pid=self.c.submit(self.prop())
        receipt=signature(self.p,"ADMISSION",{"source":sha(self.source),"parent":"tip0","proposal_digest":pid})
        with self.assertRaises(ValueError):self.c.admit(receipt)
    def test_16_competing_successors(self):
        pid=self.c.submit(self.prop());self.c.submit(self.prop("tip2"))
        self.assertEqual(self.c.admit(self.admission(pid)),"HOLD_COMPETING_SUCCESSORS")
    def test_17_stale_parent(self):
        pid=self.c.submit(self.prop())
        self.assertEqual(self.c.admit(self.admission(pid,"tip_prior")),"HOLD_STALE_ANCHOR")
    def test_18_unknown_proposal(self):
        self.assertEqual(self.c.admit(self.admission("f"*64)),"HOLD_UNKNOWN_PROPOSAL")
    def test_19_duplicate_proposal(self):
        r=self.prop();self.c.submit(r)
        with self.assertRaises(ValueError):self.c.submit(r)
    def test_20_no_auto_admit_after_tunnel(self):
        self.c.submit(self.prop())
        self.t.traverse([-.4,.6],[0,0],20)
        self.assertEqual(self.c.parent,"tip0");self.assertEqual(len(self.c.accepted),0)
if __name__=="__main__":unittest.main()
