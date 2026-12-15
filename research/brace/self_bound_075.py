"""SELF-BOUND-075 — Julia custody succession. Synthetic authorities; no external finality."""
import hashlib,json,math,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

PROTOCOL="SELF-BOUND-075/JULIA-SUCCESSION-1"
def canon(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(x): return hashlib.sha256(x).hexdigest()
def julia(c,z,steps):
    if type(steps)!=int or not 0<=steps<=10000 or len(c)!=2 or len(z)!=2 or any(type(t) not in (float,int) or not math.isfinite(t) for t in (*c,*z)):
        raise ValueError("invalid trajectory")
    z,c=complex(*z),complex(*c)
    for n in range(steps):
        z=z*z+c
        if abs(z)>2: return n+1
    return None
def checkpoint(source,tip,height):
    if type(height)!=int or height<0 or not isinstance(tip,str) or len(tip)!=64 or any(c not in "0123456789abcdef" for c in tip):
        raise ValueError("invalid checkpoint")
    return {"source":digest(source),"tip":tip,"height":height}
def signed(key,role,body):
    payload={"protocol":PROTOCOL,"role":role,"body":body}
    return {"payload":payload,"sig":key.sign(canon(payload)).hex()}
def verify(record,role,public):
    p=record["payload"]
    if p["protocol"]!=PROTOCOL or p["role"]!=role: raise ValueError("wrong signature domain")
    try:public.verify(bytes.fromhex(record["sig"]),canon(p))
    except (ValueError,InvalidSignature) as exc:raise ValueError("bad signature") from exc
    return p["body"]
def proposal(key,parent,successor,c,z,steps):
    julia(c,z,steps)
    if parent["source"]!=successor["source"] or successor["height"]<=parent["height"] or parent["tip"]==successor["tip"]:
        raise ValueError("invalid succession")
    body={"parent":parent,"successor":successor,"observation":{"c":c,"z":z,"steps":steps}}
    return signed(key,"PROPOSAL",body)
def admission(key,proposal_receipt,parent):
    return signed(key,"ADMISSION",{"parent":parent,"proposal_digest":digest(canon(proposal_receipt))})
class Custody:
    def __init__(self,source,anchor,proposer_pub,admitter_pub):
        if anchor["source"]!=digest(source):raise ValueError("wrong original source")
        self.source=source;self.anchor=anchor.copy()
        self.proposer=proposer_pub;self.admitter=admitter_pub
        self.proposals=[];self.admissions=[];self.rejections=[]
    def submit(self,r):
        b=verify(r,"PROPOSAL",self.proposer)
        p,s=b["parent"],b["successor"]
        checkpoint(self.source,p["tip"],p["height"])
        checkpoint(self.source,s["tip"],s["height"])
        julia(**b["observation"])
        if p["source"]!=digest(self.source) or s["source"]!=digest(self.source) or s["height"]<=p["height"] or s["tip"]==p["tip"]:
            raise ValueError("invalid succession claim")
        if digest(canon(r)) in {digest(canon(x)) for x in self.proposals}: raise ValueError("replayed proposal")
        self.proposals.append(r)
        return "PROPOSED_NOT_ADMITTED"
    def approve(self,r):
        b=verify(r,"ADMISSION",self.admitter)
        if b["parent"]!=self.anchor:return "HOLD_STALE_ANCHOR"
        matching=[p for p in self.proposals if digest(canon(p))==b["proposal_digest"]]
        if len(matching)!=1:return "HOLD_UNKNOWN_PROPOSAL"
        proposed=matching[0]["payload"]["body"]
        if proposed["parent"]!=self.anchor:return "HOLD_STALE_ANCHOR"
        conflicts={canon(p["payload"]["body"]["successor"]) for p in self.proposals if p["payload"]["body"]["parent"]==self.anchor}
        if len(conflicts)>1:return "HOLD_COMPETING_SUCCESSORS"
        if b["proposal_digest"] in {a["payload"]["body"]["proposal_digest"] for a in self.admissions}:
            return "HOLD_REPLAY"
        self.admissions.append(r)
        self.anchor=proposed["successor"].copy()
        return "ADMITTED"
    def current(self):return self.anchor.copy()
class Tests(unittest.TestCase):
    def setUp(self):
        self.source=b"frozen original"
        self.parent=checkpoint(self.source,"a"*64,7)
        self.next=checkpoint(self.source,"b"*64,8)
        self.other=checkpoint(self.source,"c"*64,9)
        self.p=Ed25519PrivateKey.generate();self.a=Ed25519PrivateKey.generate()
        self.c=Custody(self.source,self.parent,self.p.public_key(),self.a.public_key())
    def propose(self,to=None,frm=None,c=None):
        return proposal(self.p,frm or self.parent,to or self.next,c or [-.4,.6],[0.,0.],20)
    def test_01_julia_zero(self):self.assertIsNone(julia([0,0],[0,0],20))
    def test_02_julia_escape(self):self.assertEqual(julia([3,0],[0,0],20),1)
    def test_03_julia_nan(self):
        with self.assertRaises(ValueError):julia([float("nan"),0],[0,0],20)
    def test_04_julia_limit(self):
        with self.assertRaises(ValueError):julia([0,0],[0,0],10001)
    def test_05_initial(self):self.assertEqual(self.c.current(),self.parent)
    def test_06_proposal_not_admission(self):
        self.assertEqual(self.c.submit(self.propose()),"PROPOSED_NOT_ADMITTED")
        self.assertEqual(self.c.current(),self.parent)
    def test_07_signed_admission(self):
        r=self.propose();self.c.submit(r)
        self.assertEqual(self.c.approve(admission(self.a,r,self.parent)),"ADMITTED")
        self.assertEqual(self.c.current(),self.next)
    def test_08_two_proposals_hold(self):
        r=self.propose();s=self.propose(self.other)
        self.c.submit(r);self.c.submit(s)
        self.assertEqual(self.c.approve(admission(self.a,r,self.parent)),"HOLD_COMPETING_SUCCESSORS")
        self.assertEqual(self.c.current(),self.parent)
    def test_09_wrong_proposal_signature(self):
        r=self.propose();r["payload"]["body"]["successor"]=self.other
        with self.assertRaises(ValueError):self.c.submit(r)
    def test_10_wrong_admission_key(self):
        r=self.propose();self.c.submit(r)
        with self.assertRaises(ValueError):self.c.approve(admission(self.p,r,self.parent))
    def test_11_unknown_proposal(self):
        r=self.propose()
        self.assertEqual(self.c.approve(admission(self.a,r,self.parent)),"HOLD_UNKNOWN_PROPOSAL")
    def test_12_stale_admission(self):
        r=self.propose();self.c.submit(r)
        old=checkpoint(self.source,"f"*64,6)
        self.assertEqual(self.c.approve(admission(self.a,r,old)),"HOLD_STALE_ANCHOR")
    def test_13_replay_proposal(self):
        r=self.propose();self.c.submit(r)
        with self.assertRaises(ValueError):self.c.submit(r)
    def test_14_replay_admission(self):
        r=self.propose();self.c.submit(r);approval=admission(self.a,r,self.parent)
        self.assertEqual(self.c.approve(approval),"ADMITTED")
        self.assertEqual(self.c.approve(approval),"HOLD_STALE_ANCHOR")
    def test_15_rollback_proposal(self):
        with self.assertRaises(ValueError):self.propose(checkpoint(self.source,"b"*64,6))
    def test_16_same_tip(self):
        with self.assertRaises(ValueError):self.propose(checkpoint(self.source,"a"*64,8))
    def test_17_wrong_source(self):
        with self.assertRaises(ValueError):self.propose(checkpoint(b"other","b"*64,8))
    def test_18_forged_admission(self):
        r=self.propose();self.c.submit(r);approval=admission(self.a,r,self.parent)
        approval["payload"]["body"]["proposal_digest"]="0"*64
        with self.assertRaises(ValueError):self.c.approve(approval)
    def test_19_independent_computation_no_admission(self):
        r=self.propose();self.c.submit(r)
        for i in range(100): julia([0,0],[0,0],100)
        self.assertEqual(self.c.current(),self.parent)
    def test_20_epoch_advance_requires_fresh_proposal(self):
        r=self.propose();self.c.submit(r);self.c.approve(admission(self.a,r,self.parent))
        s=self.propose(self.other,frm=self.next)
        self.c.submit(s)
        self.assertEqual(self.c.approve(admission(self.a,s,self.next)),"ADMITTED")
        self.assertEqual(self.c.current(),self.other)
if __name__=="__main__":unittest.main()
