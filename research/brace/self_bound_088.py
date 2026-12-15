"""SELF-BOUND-088 — noisy Shor stabilizer readouts and cautious temporal voting.

Classical nine-qubit statevector + classical readout-bit noise simulator.
One physical Pauli fault at most per admitted round. A simulation oracle
checks logical fidelity; a real device cannot inspect that hidden state.
"""
import hashlib
import json
import math
import random
import unittest

from research.brace.self_bound_087 import (
    ContinuousMemory, logical, pauli, repair, fidelity, state_digest,
    PATH, N
)
from research.brace.self_bound_086 import syndrome, CORRECTION

PROTOCOL="SELF-BOUND-088/NOISY-SYNDROME-1"

def canonical(record):
    return json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(record):
    return hashlib.sha256(canonical(record)).hexdigest()

def readout(true_syndrome, readout_error, rng):
    if len(true_syndrome)!=8 or any(type(x) is not int or x not in (-1,1) for x in true_syndrome):
        raise ValueError("invalid stabilizer syndrome")
    if type(readout_error) not in (float,int) or not math.isfinite(readout_error) or not 0<=readout_error<=1:
        raise ValueError("invalid readout probability")
    return tuple(-x if rng.random()<readout_error else x for x in true_syndrome)

def vote(readouts,min_margin=3):
    """Odd repeated readouts; per-bit margin threshold (>=3 by default).

    An aggregate syndrome may never have appeared as an individual row.
    Refusal is appropriate if the syndrome is absent from decoder lookup.
    """
    if not isinstance(readouts,(tuple,list)) or len(readouts)<3 or len(readouts)%2==0:
        raise ValueError("requires odd number >=3 of observations")
    if type(min_margin) is not int or min_margin<1 or min_margin>len(readouts) or min_margin%2==0:
        raise ValueError("invalid margin")
    if any(len(row)!=8 or any(type(x) is not int or x not in (-1,1) for x in row) for row in readouts):
        raise ValueError("invalid readout")
    totals=[sum(row[i] for row in readouts) for i in range(8)]
    voted=tuple(1 if t>0 else -1 for t in totals)
    margins=[abs(x) for x in totals]
    if min(margins)<min_margin:
        return "HOLD_AMBIGUOUS",voted,margins
    if voted not in CORRECTION:
        return "HOLD_UNKNOWN_SYNDROME",voted,margins
    return "VOTE_ACCEPTED",voted,margins

def theoretical_majority_error(q,repeats):
    if type(q) not in (float,int) or not math.isfinite(q) or not 0<=q<=1:
        raise ValueError("invalid readout probability")
    if type(repeats) is not int or repeats<3 or repeats%2==0:
        raise ValueError("invalid repeat count")
    return sum(math.comb(repeats,k)*q**k*(1-q)**(repeats-k)
               for k in range(repeats//2+1,repeats+1))

class NoisyMemory:
    def __init__(self,alpha=1,beta=1j):
        self.reference=logical(alpha,beta)
        self.state=self.reference.copy()
        self.round=0
        self.stage="MANDELBROT"
        self.hold=None
        self.records=[]
        self.tip="0"*64
        self.authorized_highwater=0
        self.append("PREPARE",{"state_digest":state_digest(self.state)})
    def append(self,action,payload):
        receipt={"protocol":PROTOCOL,"sequence":len(self.records),
                 "previous":self.tip,"round":self.round,"stage":self.stage,
                 "action":action,"payload":payload}
        self.tip=sha(receipt)
        self.records.append(receipt)
        return receipt
    def pin(self):
        return len(self.records),self.tip
    def verify(self,pin=None):
        prior="0"*64
        for seq,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["sequence"]!=seq or r["previous"]!=prior:
                raise ValueError("broken chain")
            prior=sha(r)
        if prior!=self.tip:raise ValueError("incorrect chain tip")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"
    def step(self,faults=(),q=0.05,repeats=5,min_margin=3,seed=0):
        if self.hold is not None:raise ValueError("held memory cannot proceed")
        if self.stage!="MANDELBROT":raise ValueError("J-hook not complete")
        if not isinstance(faults,(tuple,list)) or any(
            not isinstance(f,(tuple,list)) or len(f)!=2 or
            f[0] not in ("X","Y","Z") or type(f[1]) is not int or
            not 0<=f[1]<N for f in faults) or len(set(qb for _,qb in faults))!=len(faults):
            raise ValueError("invalid faults")
        theoretical_majority_error(q,repeats)
        if type(min_margin) is not int or min_margin<1 or min_margin%2==0 or min_margin>repeats:
            raise ValueError("invalid margin")
        if type(seed) is not int or isinstance(seed,bool):raise ValueError("invalid seed")
        self.round+=1
        self.append("ROUND_START",{"error_weight":len(faults),"q":float(q),"repeats":repeats,
                                   "min_margin":min_margin,"seed":seed})
        for operator,qubit in faults:
            self.state=pauli(self.state,operator,qubit)
            self.append("PHYSICAL_FAULT",{"pauli":operator,"qubit":qubit,
                                          "state_digest":state_digest(self.state)})
        if len(faults)>1:
            self.hold="HOLD_MULTI_FAULT"
            self.append("HOLD",{"reason":self.hold})
            return self.hold
        # A deterministic eigenstate syndrome is available under bounded Pauli faults.
        true=syndrome(self.state)
        rng=random.Random(seed)
        observations=[readout(true,q,rng) for _ in range(repeats)]
        for index,item in enumerate(observations):
            self.append("SYNDROME_OBSERVATION",{"index":index,"signs":list(item)})
        decision,estimated,margins=vote(observations,min_margin)
        self.append("SYNDROME_VOTE",{"decision":decision,"voted":list(estimated),
                                    "margins":margins})
        if decision!="VOTE_ACCEPTED":
            self.hold=decision
            self.append("HOLD",{"reason":decision})
            return decision
        correction=CORRECTION[estimated]
        if correction is not None:
            self.state=pauli(self.state,*correction)
        score=fidelity(self.reference,self.state)
        self.append("CORRECTION",{"correction":None if correction is None else list(correction),
                                  "fidelity":round(score,12),
                                  "state_digest":state_digest(self.state)})
        if score<1-1e-10:
            self.hold="HOLD_FIDELITY"
            self.append("HOLD",{"reason":self.hold})
            return self.hold
        self.append("ROUND_QUALIFIED",{"fidelity":round(score,12)})
        for _ in range(5):
            self.stage=PATH[PATH.index(self.stage)+1]
            self.append("TRAVERSE",{})
        return "QUALIFIED"

class Qualification(unittest.TestCase):
    def test_01_no_readout_noise(self):
        self.assertEqual(readout((1,)*8,0,random.Random(1)),(1,)*8)
    def test_02_all_flip(self):
        self.assertEqual(readout((1,)*8,1,random.Random(1)),(-1,)*8)
    def test_03_invalid_probability(self):
        with self.assertRaises(ValueError):readout((1,)*8,float("nan"),random.Random(1))
    def test_04_invalid_signs(self):
        with self.assertRaises(ValueError):readout((0,)*8,.1,random.Random(1))
    def test_05_majority_unanimous(self):
        self.assertEqual(vote([(1,)*8]*5)[0],"VOTE_ACCEPTED")
    def test_06_marginal_vote_hold(self):
        rows=[(1,)*8]*4+[(-1,)*8]
        self.assertEqual(vote(rows,min_margin=5)[0],"HOLD_AMBIGUOUS")
    def test_07_invalid_even_votes(self):
        with self.assertRaises(ValueError):vote([(1,)*8]*4)
    def test_08_invalid_margin(self):
        with self.assertRaises(ValueError):vote([(1,)*8]*5,min_margin=2)
    def test_09_majority_zero(self):self.assertAlmostEqual(theoretical_majority_error(0,5),0)
    def test_10_majority_half(self):self.assertAlmostEqual(theoretical_majority_error(.5,5),.5)
    def test_11_majority_reduction(self):
        self.assertLess(theoretical_majority_error(.1,5),.1)
    def test_12_majority_three(self):self.assertAlmostEqual(theoretical_majority_error(.1,3),.028)
    def test_13_bad_repetition(self):
        with self.assertRaises(ValueError):theoretical_majority_error(.1,4)
    def test_14_noiseless_single_X(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("X",0),),q=0,repeats=5), "QUALIFIED")
    def test_15_noiseless_single_Y(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("Y",4),),q=0,repeats=5), "QUALIFIED")
    def test_16_noiseless_single_Z(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("Z",7),),q=0,repeats=5), "QUALIFIED")
    def test_17_all_27_fault_types(self):
        m=NoisyMemory()
        for op in ("X","Y","Z"):
            for qbit in range(N):
                self.assertEqual(m.step(((op,qbit),),q=0,repeats=3,seed=qbit),"QUALIFIED")
        self.assertEqual(m.round,27)
    def test_18_no_fault_qualified(self):
        self.assertEqual(NoisyMemory().step((),q=0),"QUALIFIED")
    def test_19_noisy_low_probability(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("X",3),),q=.01,repeats=9,min_margin=3,seed=42),"QUALIFIED")
    def test_20_high_noise_holds(self):
        m=NoisyMemory()
        self.assertNotEqual(m.step((("Z",2),),q=.5,repeats=5,min_margin=5,seed=5),"QUALIFIED")
    def test_21_multifault_refused(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("X",0),("X",1))),"HOLD_MULTI_FAULT")
    def test_22_hold_prevents_restart(self):
        m=NoisyMemory();m.step((("X",0),("Y",1)))
        with self.assertRaises(ValueError):m.step(())
    def test_23_continuity_two_rounds(self):
        m=NoisyMemory()
        self.assertEqual(m.step((("Y",5),),q=0),"QUALIFIED")
        self.assertEqual(m.step((("X",0),),q=0),"QUALIFIED")
        self.assertEqual(m.round,2)
    def test_24_jhook_origin(self):
        m=NoisyMemory();m.step((),q=0)
        self.assertEqual(m.stage,"MANDELBROT")
        self.assertGreater(len(m.records),5)
    def test_25_receipts_distinct(self):
        m=NoisyMemory();m.step((("X",1),),q=0)
        events=[r["action"] for r in m.records]
        self.assertIn("SYNDROME_OBSERVATION",events)
        self.assertIn("SYNDROME_VOTE",events)
        self.assertIn("CORRECTION",events)
    def test_26_same_seed(self):
        a=NoisyMemory();b=NoisyMemory()
        self.assertEqual(a.step((("Y",6),),q=.1,seed=9),b.step((("Y",6),),q=.1,seed=9))
        self.assertEqual(a.tip,b.tip)
    def test_27_pinned_growth(self):
        m=NoisyMemory();pin=m.pin();m.step((),q=0)
        self.assertEqual(m.verify(pin),"HOLD_PIN_MISMATCH")
    def test_28_tamper(self):
        m=NoisyMemory();m.step((("Z",1),),q=0)
        m.records[2]["payload"]["signs"]=[-1]*8
        with self.assertRaises(ValueError):m.verify()
    def test_29_unauthorized_highwater_unchanged(self):
        m=NoisyMemory();m.step((("X",4),),q=0)
        self.assertEqual(m.authorized_highwater,0)
    def test_30_invalid_error_rejects_without_mutation(self):
        m=NoisyMemory();tip=m.tip
        with self.assertRaises(ValueError):m.step((("Q",0),))
        self.assertEqual(m.tip,tip)
    def test_31_invalid_seed(self):
        with self.assertRaises(ValueError):NoisyMemory().step(seed=True)
    def test_32_invalid_margin_preflight(self):
        m=NoisyMemory();tip=m.tip
        with self.assertRaises(ValueError):m.step(min_margin=7,repeats=5)
        self.assertEqual(m.tip,tip)

if __name__=="__main__":unittest.main()
