"""SELF-BOUND-089: correlated syndrome evidence and independence HOLD.

Numerical Shor-code syndrome model, not hardware characterization.
Distinct batch IDs are controlled simulation metadata, not proof that
real physical measurement channels are independent.
"""
import hashlib, json, math, random, unittest
from research.brace.self_bound_086 import logical, pauli, syndrome, CORRECTION, fidelity, state_digest, N
from research.brace.self_bound_088 import vote, PATH

PROTOCOL="SELF-BOUND-089/CORRELATED-SYNDROME-1"

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()
def validate_syndrome(s):
    if not isinstance(s,(list,tuple)) or len(s)!=8 or any(type(v) is not int or v not in (-1,1) for v in s):
        raise ValueError("invalid syndrome")
    return tuple(s)
def validate_rate(q):
    if type(q) not in (float,int) or not math.isfinite(q) or not 0<=q<=1:
        raise ValueError("invalid error rate")
    return float(q)
def invert(s,mask):
    s=validate_syndrome(s)
    if not isinstance(mask,(list,tuple)) or len(mask)!=8 or any(type(b) is not bool for b in mask):
        raise ValueError("invalid mask")
    return tuple(-v if b else v for v,b in zip(s,mask))
def generate_batch(true_syndrome,group,readings=5,common_rate=0.,local_rate=0.,seed=0):
    true_syndrome=validate_syndrome(true_syndrome)
    if type(group) is not int or group<0 or type(readings) is not int or readings<3 or readings%2==0:
        raise ValueError("invalid group or count")
    validate_rate(common_rate);validate_rate(local_rate)
    if type(seed) is not int:raise ValueError("invalid seed")
    rng=random.Random(seed)
    common=[rng.random()<common_rate for _ in range(8)]
    rows=[]
    for n in range(readings):
        local=[rng.random()<local_rate for _ in range(8)]
        row=invert(invert(true_syndrome,common),local)
        rows.append({"group":group,"index":n,"syndrome":list(row)})
    return {"group":group,"seed":seed,"common_mask":common,"readings":rows,
            "model":{"common_rate":float(common_rate),"local_rate":float(local_rate)}}
def grouped_vote(batches,margin=3,min_groups=3):
    if type(min_groups) is not int or min_groups<3 or min_groups%2==0:
        raise ValueError("at least three odd independent groups required")
    if not isinstance(batches,(list,tuple)) or not batches:
        return "HOLD_MISSING_GROUPS",None,[]
    # Detect common provenance before attempting any syndrome decoding.
    ids=[b["group"] for b in batches]
    if len(set(ids))!=len(ids):
        return "HOLD_SHARED_GROUP",None,[]
    groups=[]
    seen=set()
    for batch in batches:
        group=batch["group"]
        if type(group) is not int or group<0:
            raise ValueError("invalid group")
        if group in seen:return "HOLD_SHARED_GROUP",None,groups
        seen.add(group)
        readings=batch["readings"]
        if any(type(r["group"]) is not int or r["group"]!=group or r["index"]!=i for i,r in enumerate(readings)):
            raise ValueError("nonmonotonic group readouts")
        decision,syn,margins=vote([validate_syndrome(r["syndrome"]) for r in readings],margin)
        groups.append({"group":group,"status":decision,"syndrome":syn,"margins":margins})
        if decision!="VOTE_ACCEPTED":
            return "HOLD_GROUP_AMBIGUOUS",None,groups
    if len(groups)<min_groups or len(groups)%2==0:
        return "HOLD_MISSING_GROUPS",None,groups
    candidates=[g["syndrome"] for g in groups]
    decision,estimated,margins=vote(candidates,min_groups)
    if decision!="VOTE_ACCEPTED":
        return "HOLD_CROSS_GROUP",estimated,groups
    if estimated not in CORRECTION:
        return "HOLD_UNKNOWN_SYNDROME",estimated,groups
    return "INDEPENDENT_GROUPS_ACCEPTED",estimated,groups

class CorrelatedMemory:
    def __init__(self,alpha=1,beta=1j):
        self.original=logical(alpha,beta);self.state=self.original.copy()
        self.round=0;self.stage="MANDELBROT";self.hold=None
        self.records=[];self.tip="0"*64;self.authorized_highwater=0
        self.append("PREPARE",{"state_digest":state_digest(self.state)})
    def append(self,action,payload):
        r={"protocol":PROTOCOL,"seq":len(self.records),"previous":self.tip,
           "round":self.round,"stage":self.stage,"action":action,"payload":payload}
        self.tip=digest(r);self.records.append(r)
    def pin(self):return len(self.records),self.tip
    def verify(self,pin=None):
        old="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["seq"]!=i or r["previous"]!=old:
                raise ValueError("chain broken")
            old=digest(r)
        if old!=self.tip:raise ValueError("tip mismatch")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"
    def step(self,faults=(),groups=3,readings=5,common_rate=0.,local_rate=0.,seed=13):
        if self.hold is not None or self.stage!="MANDELBROT":raise ValueError("held or incomplete round")
        if not isinstance(faults,(tuple,list)) or any(
            not isinstance(f,(tuple,list)) or len(f)!=2 or f[0] not in ("X","Y","Z")
            or type(f[1]) is not int or not 0<=f[1]<N for f in faults
        ) or len(set(f[1] for f in faults))!=len(faults):raise ValueError("invalid faults")
        if type(groups) is not int or groups<1 or groups>21 or type(readings) is not int or readings<3 or readings%2==0:
            raise ValueError("invalid batch design")
        validate_rate(common_rate);validate_rate(local_rate)
        if type(seed) is not int:raise ValueError("invalid seed")
        self.round+=1
        self.append("ROUND_START",{"groups":groups,"readings":readings,"common_rate":float(common_rate),
                                   "local_rate":float(local_rate),"seed":seed})
        for kind,q in faults:
            self.state=pauli(self.state,kind,q)
            self.append("FAULT",{"pauli":kind,"qubit":q,"state":state_digest(self.state)})
        if len(faults)>1:
            self.hold="HOLD_MULTI_FAULT";self.append("HOLD",{"reason":self.hold});return self.hold
        true=syndrome(self.state)
        batches=[generate_batch(true,group=g,readings=readings,common_rate=common_rate,
                                local_rate=local_rate,seed=seed+1009*g) for g in range(groups)]
        for batch in batches:
            self.append("BATCH",batch)
        result,voted,details=grouped_vote(batches,min_groups=3)
        self.append("INDEPENDENCE_GATE",{"decision":result,"voted":None if voted is None else list(voted),
                                        "groups":[{"group":d["group"],"status":d["status"],
                                                   "syndrome":list(d["syndrome"]),"margins":d["margins"]} for d in details]})
        if result!="INDEPENDENT_GROUPS_ACCEPTED":
            self.hold=result;self.append("HOLD",{"reason":result});return result
        fix=CORRECTION[voted]
        if fix is not None:self.state=pauli(self.state,*fix)
        score=fidelity(self.original,self.state)
        self.append("RECOVERY",{"correction":None if fix is None else list(fix),
                               "fidelity":round(score,12),"state":state_digest(self.state)})
        if score<1-1e-10:
            self.hold="HOLD_FIDELITY";self.append("HOLD",{"reason":self.hold});return self.hold
        self.append("ROUND_QUALIFIED",{"fidelity":round(score,12)})
        for _ in range(5):
            self.stage=PATH[PATH.index(self.stage)+1]
            self.append("TRAVERSE",{})
        return "QUALIFIED"

class Qualification(unittest.TestCase):
    def setUp(self):self.s=(1,1,1,1,1,1,1,1)
    def batch(self,g,rate=0,local=0):
        return generate_batch(self.s,g,5,rate,local,11+g*1009)
    def test_01_mask_identity(self):self.assertEqual(invert(self.s,[False]*8),self.s)
    def test_02_mask_all(self):self.assertEqual(invert(self.s,[True]*8),(-1,)*8)
    def test_03_invalid_mask(self):
        with self.assertRaises(ValueError):invert(self.s,[0]*8)
    def test_04_invalid_rate(self):
        with self.assertRaises(ValueError):validate_rate(-.1)
    def test_05_invalid_nan(self):
        with self.assertRaises(ValueError):validate_rate(float("nan"))
    def test_06_independent_all_agree(self):
        self.assertEqual(grouped_vote([self.batch(i) for i in range(3)])[0],"INDEPENDENT_GROUPS_ACCEPTED")
    def test_07_single_group_hold(self):
        self.assertEqual(grouped_vote([self.batch(0)])[0],"HOLD_MISSING_GROUPS")
    def test_08_duplicate_group_hold(self):
        self.assertEqual(grouped_vote([self.batch(0)]*3)[0],"HOLD_SHARED_GROUP")
    def test_09_two_groups_hold(self):
        self.assertEqual(grouped_vote([self.batch(i) for i in range(2)])[0],"HOLD_MISSING_GROUPS")
    def test_10_even_groups_hold(self):
        self.assertEqual(grouped_vote([self.batch(i) for i in range(4)])[0],"HOLD_MISSING_GROUPS")
    def test_11_correlated_100pct_common(self):
        b=self.batch(0,1)
        self.assertEqual(len(set(tuple(x["syndrome"]) for x in b["readings"])),1)
        self.assertNotEqual(tuple(b["readings"][0]["syndrome"]),self.s)
    def test_12_shared_group_false_confidence_hold(self):
        b=self.batch(0,1)
        self.assertEqual(grouped_vote([b,b,b])[0],"HOLD_SHARED_GROUP")
    def test_13_independent_correlated_groups_no_guarantee(self):
        # Independent identifiers are synthetic metadata, NOT independent
        # validation of physical evidence. Wrong common-mode groups can agree.
        batches=[self.batch(i,1) for i in range(3)]
        result,_,_=grouped_vote(batches)
        self.assertEqual(result,"HOLD_GROUP_AMBIGUOUS")
    def test_14_group_ambiguity_hold(self):
        b=self.batch(0)
        b["readings"][0]["syndrome"]=[-1]*8
        self.assertEqual(grouped_vote([b,self.batch(1),self.batch(2)],margin=5)[0],"HOLD_GROUP_AMBIGUOUS")
    def test_15_corrupt_index_reject(self):
        b=self.batch(0);b["readings"][2]["index"]=9
        with self.assertRaises(ValueError):grouped_vote([b,self.batch(1),self.batch(2)])
    def test_16_zero_noise_X(self):
        m=CorrelatedMemory();self.assertEqual(m.step((("X",2),)),"QUALIFIED")
    def test_17_zero_noise_Y(self):
        m=CorrelatedMemory();self.assertEqual(m.step((("Y",4),)),"QUALIFIED")
    def test_18_zero_noise_Z(self):
        m=CorrelatedMemory();self.assertEqual(m.step((("Z",7),)),"QUALIFIED")
    def test_19_all_27_sequential(self):
        m=CorrelatedMemory()
        for kind in ("X","Y","Z"):
            for q in range(9):
                self.assertEqual(m.step(((kind,q),),seed=q),"QUALIFIED")
        self.assertEqual(m.round,27)
    def test_20_no_fault(self):self.assertEqual(CorrelatedMemory().step(),"QUALIFIED")
    def test_21_one_group_refusal(self):
        self.assertEqual(CorrelatedMemory().step(groups=1),"HOLD_MISSING_GROUPS")
    def test_22_multi_fault_hold(self):
        self.assertEqual(CorrelatedMemory().step((("X",0),("Z",1))),"HOLD_MULTI_FAULT")
    def test_23_hold_stops_future(self):
        m=CorrelatedMemory();m.step(groups=1)
        with self.assertRaises(ValueError):m.step()
    def test_24_repeated_history(self):
        m=CorrelatedMemory();m.step();m.step((("X",1),))
        self.assertEqual(m.verify(),"MATCH_LOCAL_CHAIN")
    def test_25_batch_receipts(self):
        m=CorrelatedMemory();m.step()
        self.assertEqual(sum(x["action"]=="BATCH" for x in m.records),3)
    def test_26_jhook_returns(self):
        m=CorrelatedMemory();m.step()
        self.assertEqual(m.stage,"MANDELBROT")
    def test_27_not_promotion(self):
        m=CorrelatedMemory();m.step()
        self.assertEqual(m.authorized_highwater,0)
    def test_28_tampering(self):
        m=CorrelatedMemory();m.step()
        b=next(r for r in m.records if r["action"]=="BATCH")
        b["payload"]["readings"][0]["syndrome"][0]*=-1
        with self.assertRaises(ValueError):m.verify()
    def test_29_external_pin(self):
        m=CorrelatedMemory();pin=m.pin();m.step()
        self.assertEqual(m.verify(pin),"HOLD_PIN_MISMATCH")
    def test_30_invalid_design_unchanged(self):
        m=CorrelatedMemory();pin=m.pin()
        with self.assertRaises(ValueError):m.step(groups=0)
        self.assertEqual(m.pin(),pin)
    def test_31_bad_seed_unchanged(self):
        m=CorrelatedMemory();pin=m.pin()
        with self.assertRaises(ValueError):m.step(seed=True)
        self.assertEqual(m.pin(),pin)
    def test_32_repeatable_seed(self):
        a=CorrelatedMemory();b=CorrelatedMemory()
        self.assertEqual(a.step(seed=17),b.step(seed=17))
        self.assertEqual(a.tip,b.tip)

if __name__=="__main__":unittest.main()
