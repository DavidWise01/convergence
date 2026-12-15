"""SELF-BOUND-087: continuous logical Shor memory under bounded stochastic noise.

The nine-qubit logical state is not reset between rounds in each trajectory.
Multi-error rounds terminate qualification with HOLD_MULTI_FAULT, not an
asserted logical failure; all results are synthetic ideal-code simulations.
"""
import hashlib
import json
import math
import random
import unittest
from research.brace.self_bound_086 import (
    N, logical, pauli, repair, fidelity, trial_noise, correctable_probability,
    state_digest,
)

PROTOCOL="SELF-BOUND-087/LOGICAL-LIFETIME-1"
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")

def encode(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(row):
    return hashlib.sha256(encode(row)).hexdigest()

def survival_lower_bound(p,rounds):
    if type(rounds) is not int or rounds<0:
        raise ValueError("invalid lifetime")
    return correctable_probability(p)**rounds

class ContinuousMemory:
    def __init__(self,alpha=1,beta=1j):
        self.original=logical(alpha,beta)
        self.state=self.original.copy()
        self.stage="MANDELBROT"
        self.round=0
        self.tip="0"*64
        self.receipts=[]
        self.hold=None
        self.authorized_highwater=0
        self.append("PREPARE",{"state_digest":state_digest(self.state)})
    def append(self,kind,payload):
        row={"protocol":PROTOCOL,"sequence":len(self.receipts),
             "previous":self.tip,"round":self.round,"stage":self.stage,
             "kind":kind,"payload":payload}
        self.tip=sha(row)
        self.receipts.append(row)
        return row
    def advance(self):
        if self.hold is not None:
            raise ValueError("held memory cannot traverse")
        self.stage=PATH[PATH.index(self.stage)+1]
        self.append("TRAVERSE",{})
        return self.stage
    def step(self,faults):
        if self.hold is not None:
            raise ValueError("held memory cannot advance")
        if self.stage!="MANDELBROT":
            raise ValueError("incomplete J-hook loop")
        if not isinstance(faults,(list,tuple)) or any(
            not isinstance(f,(tuple,list)) or len(f)!=2 or
            f[0] not in ("X","Y","Z") or type(f[1]) is not int or
            f[1]<0 or f[1]>=N for f in faults
        ) or len({f[1] for f in faults})!=len(faults):
            raise ValueError("invalid error set")
        self.round+=1
        self.append("ROUND_START",{"error_weight":len(faults)})
        for kind,qubit in faults:
            self.state=pauli(self.state,kind,qubit)
            self.append("PHYSICAL_FAULT",{"operator":kind,"qubit":qubit,"state_digest":state_digest(self.state)})
        before=fidelity(self.original,self.state)
        if len(faults)>1:
            self.hold="HOLD_MULTI_FAULT"
            self.append("HOLD",{"reason":self.hold,"fidelity_before":round(before,12),
                                "fault_count":len(faults)})
            return self.hold
        self.state,syndrome,correction=repair(self.state)
        after=fidelity(self.original,self.state)
        self.append("RECOVERY",{"syndrome":list(syndrome),
                 "correction":None if correction is None else list(correction),
                 "fidelity_before":round(before,12),"fidelity_after":round(after,12),
                 "state_digest":state_digest(self.state)})
        if after<1-1e-10:
            self.hold="HOLD_FIDELITY"
            self.append("HOLD",{"reason":self.hold,"fidelity_after":after})
            return self.hold
        self.append("ROUND_QUALIFIED",{"fidelity":round(after,12)})
        for _ in range(5):
            self.advance()
        return "QUALIFIED"
    def pin(self):return len(self.receipts),self.tip
    def verify(self,pin=None):
        old="0"*64
        for i,row in enumerate(self.receipts):
            if row["protocol"]!=PROTOCOL or row["sequence"]!=i or row["previous"]!=old:
                raise ValueError("broken receipt chain")
            old=sha(row)
        if old!=self.tip:raise ValueError("tip mismatch")
        if pin is not None and pin!=self.pin():
            return "HOLD_PIN_MISMATCH"
        return "MATCH_LOCAL_CHAIN"
    def outcome(self):
        return {"qualified_rounds":self.round-(1 if self.hold else 0),
                "first_hold_round":self.round if self.hold else None,
                "status":self.hold or "QUALIFIED",
                "last_fidelity":round(fidelity(self.original,self.state),12),
                "receipt_count":len(self.receipts),"tip":self.tip}

def population(p,rounds=10,trajectories=100,seed=101):
    if (type(rounds) is not int or rounds<0 or rounds>1000 or
       type(trajectories) is not int or not 1<=trajectories<=5000 or
       type(seed) is not int or isinstance(seed,bool)):
        raise ValueError("invalid population parameters")
    correctable_probability(p)
    rng=random.Random(seed)
    status_counts={"QUALIFIED":0,"HOLD_MULTI_FAULT":0}
    first_holds=[0]*(rounds+1)
    examples=[]
    for index in range(trajectories):
        m=ContinuousMemory()
        for _ in range(rounds):
            fault=trial_noise(rng,p)
            status=m.step(fault)
            if status!="QUALIFIED":
                break
        status_counts[m.outcome()["status"]]+=1
        if m.hold is not None:first_holds[m.round]+=1
        if index<3:examples.append(m.outcome())
        if m.authorized_highwater!=0:raise AssertionError("custody promotion")
        if m.verify()!="MATCH_LOCAL_CHAIN":raise AssertionError("chain")
    return {"p":float(p),"rounds":rounds,"trajectories":trajectories,
            "seed":seed,"counts":status_counts,"first_holds":first_holds,
            "empirical_qualified_fraction":status_counts["QUALIFIED"]/trajectories,
            "theoretical_qualified_fraction":survival_lower_bound(p,rounds),
            "examples":examples}

class Qualification(unittest.TestCase):
    def test_01_zero_round_bound(self):self.assertAlmostEqual(survival_lower_bound(.5,0),1)
    def test_02_zero_noise_bound(self):self.assertAlmostEqual(survival_lower_bound(0,12),1)
    def test_03_one_round_formula(self):self.assertAlmostEqual(survival_lower_bound(.1,1),correctable_probability(.1))
    def test_04_monotonic_round_bound(self):self.assertLess(survival_lower_bound(.1,5),survival_lower_bound(.1,4))
    def test_05_invalid_round_count(self):
        with self.assertRaises(ValueError):survival_lower_bound(.1,-1)
    def test_06_prepare(self):
        m=ContinuousMemory()
        self.assertEqual((m.round,m.stage,m.hold),(0,"MANDELBROT",None))
    def test_07_no_fault_recovery(self):
        m=ContinuousMemory();self.assertEqual(m.step(()),"QUALIFIED")
        self.assertAlmostEqual(fidelity(m.state,m.original),1)
    def test_08_single_X(self):
        m=ContinuousMemory();self.assertEqual(m.step((("X",3),)),"QUALIFIED")
    def test_09_single_Y(self):
        m=ContinuousMemory();self.assertEqual(m.step((("Y",4),)),"QUALIFIED")
    def test_10_single_Z(self):
        m=ContinuousMemory();self.assertEqual(m.step((("Z",7),)),"QUALIFIED")
    def test_11_all_27_sequential(self):
        m=ContinuousMemory(1+2j,-3+4j)
        for op in ("X","Y","Z"):
            for q in range(9):
                self.assertEqual(m.step(((op,q),)),"QUALIFIED")
        self.assertEqual(m.round,27)
        self.assertAlmostEqual(fidelity(m.state,m.original),1)
    def test_12_no_reset_between_rounds(self):
        m=ContinuousMemory()
        m.step((("X",0),))
        original_id=id(m.state)
        m.step((("Z",8),))
        self.assertEqual(m.round,2)
        self.assertNotEqual(id(m.state),original_id)
    def test_13_multifault_hold(self):
        m=ContinuousMemory()
        self.assertEqual(m.step((("X",0),("Y",4))),"HOLD_MULTI_FAULT")
        self.assertEqual(m.outcome()["first_hold_round"],1)
    def test_14_hold_stops_future(self):
        m=ContinuousMemory();m.step((("X",0),("X",1)))
        with self.assertRaises(ValueError):m.step(())
    def test_15_hold_stops_jhook(self):
        m=ContinuousMemory();m.step((("X",0),("X",1)))
        with self.assertRaises(ValueError):m.advance()
    def test_16_faults_retained_before_hold(self):
        m=ContinuousMemory();m.step((("X",0),("X",1)))
        self.assertEqual(sum(r["kind"]=="PHYSICAL_FAULT" for r in m.receipts),2)
    def test_17_duplicate_qubit_preflight(self):
        m=ContinuousMemory();before=m.pin()
        with self.assertRaises(ValueError):m.step((("X",0),("Z",0)))
        self.assertEqual(m.pin(),before)
    def test_18_bad_pauli_preflight(self):
        m=ContinuousMemory()
        with self.assertRaises(ValueError):m.step((("Q",0),))
        self.assertEqual(m.round,0)
    def test_19_bad_qubit_preflight(self):
        m=ContinuousMemory()
        with self.assertRaises(ValueError):m.step((("X",9),))
    def test_20_incomplete_jhook_refusal(self):
        m=ContinuousMemory();m.advance()
        with self.assertRaises(ValueError):m.step(())
    def test_21_jhook_origin_keeps_history(self):
        m=ContinuousMemory();m.step((("Y",1),))
        self.assertEqual(m.stage,"MANDELBROT")
        self.assertGreater(len(m.receipts),6)
    def test_22_zero_noise_population(self):
        a=population(0,6,18,3)
        self.assertEqual(a["counts"]["QUALIFIED"],18)
    def test_23_full_noise_population(self):
        a=population(1,3,18,3)
        self.assertEqual(a["counts"]["HOLD_MULTI_FAULT"],18)
        self.assertEqual(a["first_holds"][1],18)
    def test_24_empirical_vs_analytic(self):
        a=population(.07,6,400,44)
        self.assertLess(abs(a["empirical_qualified_fraction"]-a["theoretical_qualified_fraction"]),.09)
    def test_25_seed_reproducible(self):
        self.assertEqual(population(.12,5,40,6),population(.12,5,40,6))
    def test_26_hold_round_count(self):
        a=population(1,5,7,1)
        self.assertEqual(sum(a["first_holds"]),7)
    def test_27_zero_rounds(self):
        a=population(.5,0,10,2)
        self.assertEqual(a["counts"]["QUALIFIED"],10)
    def test_28_tamper_detection(self):
        m=ContinuousMemory();m.step((("X",0),))
        m.receipts[1]["payload"]["error_weight"]=9
        with self.assertRaises(ValueError):m.verify()
    def test_29_pin_detects_growth(self):
        m=ContinuousMemory();pin=m.pin();m.step(())
        self.assertEqual(m.verify(pin),"HOLD_PIN_MISMATCH")
    def test_30_no_custody_promotion(self):
        m=ContinuousMemory()
        for _ in range(9):m.step((("Y",2),))
        self.assertEqual(m.authorized_highwater,0)
    def test_31_bad_population_size(self):
        with self.assertRaises(ValueError):population(.1,5,0)
    def test_32_bad_seed(self):
        with self.assertRaises(ValueError):population(.1,5,10,True)
if __name__=="__main__":unittest.main()
