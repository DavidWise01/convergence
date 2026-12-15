"""SELF-BOUND-086: seeded stochastic Shor noise and conservative logical-memory trials.

Exact 512-component statevector math, synthetic numerical simulation.
No physical quantum device, wormhole, or external custody is claimed.
"""
import hashlib
import json
import math
import unittest
import random
import math

import numpy as np

PROTOCOL = "SELF-BOUND-086/STOCHASTIC-MEMORY-1"
N = 9
SIZE = 1 << N
PATH = ("MANDELBROT", "JULIA", "ER_TUNNEL", "J_HOOK", "ORIGIN_0", "MANDELBROT")

def validate(v):
    a = np.asarray(v, dtype=complex)
    if a.shape != (SIZE,) or not np.all(np.isfinite(a)):
        raise ValueError("invalid nine-qubit state")
    norm = np.linalg.norm(a)
    if norm == 0:
        raise ValueError("zero state")
    return a / norm

def mask(qubit):
    if type(qubit) is not int or not 0 <= qubit < N:
        raise ValueError("invalid qubit")
    return 1 << (N - 1 - qubit)

def pauli(v, name, qubit):
    if name not in ("I", "X", "Y", "Z"):
        raise ValueError("invalid Pauli")
    x = validate(v)
    bit = mask(qubit)
    if name == "I":
        return x
    idx = np.arange(SIZE)
    one = ((idx & bit) != 0)
    if name == "Z":
        return x * np.where(one, -1, 1)
    out = x[idx ^ bit]
    if name == "X":
        return out
    # Y|0> = i|1>, Y|1> = -i|0>
    return out * np.where(one, 1j, -1j)

def stabilizer(v, kind, indices):
    x = validate(v)
    if kind not in ("X", "Z"):
        raise ValueError("invalid stabilizer")
    for q in indices:
        x = pauli(x, kind, q)
    return x

# Six Z-pair parity checks for bit errors.
# Two X-type checks distinguish which triple has a phase error.
GENERATORS = (
    ("Z", (0,1)), ("Z", (1,2)),
    ("Z", (3,4)), ("Z", (4,5)),
    ("Z", (6,7)), ("Z", (7,8)),
    ("X", (0,1,2,3,4,5)),
    ("X", (3,4,5,6,7,8)),
)

def triple(sign):
    block = np.zeros(8, complex)
    block[0] = 1 / math.sqrt(2)
    block[7] = sign / math.sqrt(2)
    return block

ZERO = np.kron(np.kron(triple(1), triple(1)), triple(1))
ONE = np.kron(np.kron(triple(-1), triple(-1)), triple(-1))

def logical(alpha, beta):
    a, b = complex(alpha), complex(beta)
    if not all(math.isfinite(z.real) and math.isfinite(z.imag) for z in (a,b)):
        raise ValueError("invalid logical amplitudes")
    value = a*ZERO + b*ONE
    return validate(value)

def syndrome(v):
    x = validate(v)
    signs = []
    for kind, inds in GENERATORS:
        g = stabilizer(x, kind, inds)
        e = np.vdot(x, g)
        if abs(e.imag) > 1e-9 or abs(abs(e.real)-1) > 1e-9:
            raise ValueError("indeterminate stabilizer: sampling required")
        signs.append(1 if e.real > 0 else -1)
    return tuple(signs)

def _lookup():
    basis = logical(1,1j)
    out = {syndrome(basis): None}
    for q in range(N):
        for operator in ("X","Y","Z"):
            syn = syndrome(pauli(basis,operator,q))
            out.setdefault(syn,(operator,q))
    return out

CORRECTION = _lookup()

def repair(v):
    x = validate(v)
    syn = syndrome(x)
    if syn not in CORRECTION:
        raise ValueError("syndrome beyond qualified single-error set")
    correction = CORRECTION[syn]
    if correction is not None:
        x = pauli(x,*correction)
    return x,syn,correction

def fidelity(a,b):
    return float(abs(np.vdot(validate(a),validate(b)))**2)

def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def state_digest(state):
    v=validate(state)
    return digest([[round(float(z.real),12),round(float(z.imag),12)] for z in v])

class ShorLedger:
    def __init__(self, alpha=1, beta=1j):
        self.original = logical(alpha,beta)
        self.state = self.original.copy()
        self.stage = "MANDELBROT"
        self.records = []
        self.tip = "0"*64
        self.authorized_highwater = 0
        self.record("ENCODE",{})
    def record(self,action,parameters):
        receipt = {"protocol":PROTOCOL,"sequence":len(self.records),
                   "previous":self.tip,"stage":self.stage,"action":action,
                   "parameters":parameters,"state_digest":state_digest(self.state)}
        self.tip = digest(receipt)
        self.records.append(receipt)
        return receipt
    def error(self,operator,q):
        self.state=pauli(self.state,operator,q)
        return self.record("PAULI_ERROR",{"operator":operator,"qubit":q})
    def correct(self):
        self.state,syn,fix=repair(self.state)
        self.record("SYNDROME_RECOVERY",{"syndrome":list(syn),
                                      "correction":None if fix is None else list(fix)})
        return syn,fix
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        return self.record("TRAVERSE",{})
    def pin(self):
        return len(self.records),self.tip
    def verify(self,pin=None):
        previous="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["sequence"]!=i or r["previous"]!=previous:
                raise ValueError("invalid predecessor chain")
            previous=digest(r)
        if previous!=self.tip:
            raise ValueError("incorrect tip")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"

class Qualification(unittest.TestCase):
    def setUp(self):
        self.psi=logical(1,1j)
    def test_01_codeword_norms(self):
        self.assertAlmostEqual(np.linalg.norm(ZERO),1)
        self.assertAlmostEqual(np.linalg.norm(ONE),1)
    def test_02_codewords_orthogonal(self):
        self.assertAlmostEqual(abs(np.vdot(ZERO,ONE)),0)
    def test_03_joint_norm(self):
        self.assertAlmostEqual(np.linalg.norm(self.psi),1)
    def test_04_invalid_logical(self):
        with self.assertRaises(ValueError):logical(0,0)
    def test_05_invalid_index(self):
        with self.assertRaises(ValueError):pauli(self.psi,"X",9)
    def test_06_invalid_pauli(self):
        with self.assertRaises(ValueError):pauli(self.psi,"Q",0)
    def test_07_code_stabilizers(self):
        self.assertEqual(syndrome(self.psi),(1,)*8)
    def test_08_stabilizers_on_zero(self):
        self.assertEqual(syndrome(ZERO),(1,)*8)
    def test_09_stabilizers_on_one(self):
        self.assertEqual(syndrome(ONE),(1,)*8)
    def test_10_distinct_syndrome_sets(self):
        self.assertEqual(len(CORRECTION),22)  # 1 no-error + 9 X + 9 Y + 3 Z
    def test_11_all_X_recovered(self):
        for q in range(N):
            self.assertAlmostEqual(fidelity(repair(pauli(self.psi,"X",q))[0],self.psi),1)
    def test_12_all_Y_recovered(self):
        for q in range(N):
            self.assertAlmostEqual(fidelity(repair(pauli(self.psi,"Y",q))[0],self.psi),1)
    def test_13_all_Z_recovered(self):
        for q in range(N):
            self.assertAlmostEqual(fidelity(repair(pauli(self.psi,"Z",q))[0],self.psi),1)
    def test_14_zero_basis_errors(self):
        for op in ("X","Y","Z"):
            for q in range(N):
                self.assertAlmostEqual(fidelity(repair(pauli(ZERO,op,q))[0],ZERO),1)
    def test_15_one_basis_errors(self):
        for op in ("X","Y","Z"):
            for q in range(N):
                self.assertAlmostEqual(fidelity(repair(pauli(ONE,op,q))[0],ONE),1)
    def test_16_all_single_pauli_fidelity(self):
        for op in ("X","Y","Z"):
            for q in range(N):
                self.assertGreater(fidelity(repair(pauli(self.psi,op,q))[0],self.psi),1-1e-10)
    def test_17_X_syndrome_distinct(self):
        self.assertEqual(len({syndrome(pauli(self.psi,"X",q)) for q in range(N)}),N)
    def test_18_Y_syndrome_distinct(self):
        self.assertEqual(len({syndrome(pauli(self.psi,"Y",q)) for q in range(N)}),N)
    def test_19_Z_degenerate_by_block(self):
        self.assertEqual(len({syndrome(pauli(self.psi,"Z",q)) for q in range(N)}),3)
    def test_20_commutation_equivalence(self):
        self.assertAlmostEqual(fidelity(pauli(pauli(self.psi,"X",0),"Z",0),
                                        pauli(self.psi,"Y",0)),1)
    def test_21_single_error_unique_classes(self):
        for syn in CORRECTION:
            self.assertEqual(len(syn),8)
    def test_22_unknown_mixed_syndrome(self):
        superposed=validate(self.psi+pauli(self.psi,"X",0))
        with self.assertRaises(ValueError):syndrome(superposed)
    def test_23_ledger_encode(self):
        self.assertEqual(ShorLedger().records[0]["action"],"ENCODE")
    def test_24_ledger_recovery(self):
        ledger=ShorLedger();ledger.error("Y",4);ledger.correct()
        self.assertAlmostEqual(fidelity(ledger.state,ledger.original),1)
    def test_25_error_receipt_retained(self):
        ledger=ShorLedger();ledger.error("Z",7);ledger.correct()
        self.assertEqual([r["action"] for r in ledger.records],
                         ["ENCODE","PAULI_ERROR","SYNDROME_RECOVERY"])
    def test_26_traversal_return(self):
        ledger=ShorLedger()
        for _ in range(5):ledger.advance()
        self.assertEqual(ledger.stage,"MANDELBROT")
    def test_27_origin_preserves_history(self):
        ledger=ShorLedger()
        for _ in range(4):ledger.advance()
        self.assertEqual((ledger.stage,len(ledger.records)),("ORIGIN_0",5))
    def test_28_no_custody_promotion(self):
        ledger=ShorLedger();ledger.error("X",0);ledger.correct()
        self.assertEqual(ledger.authorized_highwater,0)
    def test_29_chain_tamper(self):
        ledger=ShorLedger();ledger.error("Y",2)
        ledger.records[1]["parameters"]["qubit"]=3
        with self.assertRaises(ValueError):ledger.verify()
    def test_30_stale_pin(self):
        ledger=ShorLedger();pin=ledger.pin();ledger.advance()
        self.assertEqual(ledger.verify(pin),"HOLD_PIN_MISMATCH")
    def test_31_history_qualifies(self):
        ledger=ShorLedger();ledger.error("Z",5);ledger.correct()
        self.assertEqual(ledger.verify(),"MATCH_LOCAL_CHAIN")
    def test_32_two_errors_not_guaranteed(self):
        # A double error can have a single-error syndrome but must not be
        # interpreted as a guaranteed correctable error.
        state=pauli(pauli(self.psi,"X",0),"X",1)
        corrected,_,_=repair(state)
        self.assertLess(fidelity(corrected,self.psi),.5)
    def test_33_pauli_X_involution(self):
        self.assertAlmostEqual(fidelity(pauli(pauli(self.psi,"X",1),"X",1),self.psi),1)
    def test_34_pauli_Z_involution(self):
        self.assertAlmostEqual(fidelity(pauli(pauli(self.psi,"Z",6),"Z",6),self.psi),1)
    def test_35_pauli_Y_involution(self):
        self.assertAlmostEqual(fidelity(pauli(pauli(self.psi,"Y",7),"Y",7),self.psi),1)
    def test_36_global_phase_invariance(self):
        self.assertAlmostEqual(fidelity(self.psi,1j*self.psi),1)


class LogicalMemory(ShorLedger):
    """Bounded logical memory: at most one Pauli fault per completed round."""
    def __init__(self,alpha=1,beta=1j):
        super().__init__(alpha,beta)
        self.epoch=0
        self.qualified_epochs=[]
    def cycle(self,fault=None):
        # Reject out-of-scope rounds BEFORE any state or ledger mutation.
        if fault is not None:
            if not isinstance(fault,tuple) or len(fault)!=2:
                raise ValueError("one Pauli fault tuple required")
            operator,qubit=fault
            if operator not in ("X","Y","Z") or type(qubit) is not int or not 0<=qubit<N:
                raise ValueError("invalid Pauli fault")
        if self.stage!="MANDELBROT":
            raise ValueError("cycle requires fully returned J-hook")
        epoch=self.epoch+1
        if fault is not None:
            self.error(*fault)
        syndrome,correction=self.correct()
        score=fidelity(self.original,self.state)
        if score < 1-1e-10:
            self.record("ROUND_HOLD",{"epoch":epoch,"fidelity":score,
                     "reason":"LOGICAL_FIDELITY"})
            raise ValueError("logical memory fidelity lost")
        self.record("ROUND_QUALIFIED",{"epoch":epoch,"fidelity":round(score,12),
                    "fault":list(fault) if fault is not None else None,
                    "syndrome":list(syndrome),
                    "correction":list(correction) if correction is not None else None})
        for _ in range(5):
            self.advance()
        self.epoch=epoch
        self.qualified_epochs.append(epoch)
        return score
    def verify_memory(self,pin=None):
        result=self.verify(pin)
        if result!="MATCH_LOCAL_CHAIN":
            return result
        epoch_receipts=[r for r in self.records if r["action"]=="ROUND_QUALIFIED"]
        if len(epoch_receipts)!=self.epoch or self.qualified_epochs!=list(range(1,self.epoch+1)):
            raise ValueError("nonmonotonic or missing round")
        if [r["parameters"]["epoch"] for r in epoch_receipts]!=self.qualified_epochs:
            raise ValueError("round ledger mismatch")
        if self.authorized_highwater!=0:
            raise ValueError("simulation may not promote external authority")
        return "MATCH_LOGICAL_MEMORY"

class MemoryQualification(unittest.TestCase):
    def test_37_idle_round(self):
        m=LogicalMemory()
        self.assertAlmostEqual(m.cycle(),1)
        self.assertEqual(m.verify_memory(),"MATCH_LOGICAL_MEMORY")
    def test_38_three_fault_types_across_rounds(self):
        m=LogicalMemory()
        for error in (("X",0),("Y",4),("Z",8)):
            self.assertAlmostEqual(m.cycle(error),1)
        self.assertEqual(m.epoch,3)
        self.assertEqual(m.verify_memory(),"MATCH_LOGICAL_MEMORY")
    def test_39_all_27_faults_sequentially(self):
        m=LogicalMemory()
        for operator in ("X","Y","Z"):
            for qubit in range(9):
                self.assertGreater(m.cycle((operator,qubit)),1-1e-10)
        self.assertEqual(m.epoch,27)
        self.assertEqual(m.verify_memory(),"MATCH_LOGICAL_MEMORY")
    def test_40_repeated_corrections_preserve_complex_phase(self):
        m=LogicalMemory(1+2j,-3+1j)
        for epoch in range(36):
            self.assertAlmostEqual(m.cycle((("X","Y","Z")[epoch%3],epoch%9)),1)
        self.assertAlmostEqual(fidelity(m.state,m.original),1)
    def test_41_one_qualifying_round_keeps_all_events(self):
        m=LogicalMemory()
        m.cycle(("Y",3))
        actions=[r["action"] for r in m.records]
        self.assertEqual(actions.count("PAULI_ERROR"),1)
        self.assertEqual(actions.count("SYNDROME_RECOVERY"),1)
        self.assertEqual(actions.count("ROUND_QUALIFIED"),1)
        self.assertEqual(actions.count("TRAVERSE"),5)
    def test_42_zero_is_not_ledger_reset(self):
        m=LogicalMemory()
        m.cycle(("Z",2))
        length=len(m.records)
        m.cycle(("X",6))
        self.assertGreater(len(m.records),length)
        self.assertEqual(m.stage,"MANDELBROT")
    def test_43_no_authority_promotion(self):
        m=LogicalMemory()
        for _ in range(12): m.cycle(("Z",5))
        self.assertEqual(m.authorized_highwater,0)
    def test_44_invalid_fault_does_not_mutate(self):
        m=LogicalMemory()
        tip=m.tip
        with self.assertRaises(ValueError):m.cycle((("X",0),("Y",1)))
        self.assertEqual(m.tip,tip)
        self.assertEqual(m.epoch,0)
    def test_45_invalid_pauli_preflight(self):
        m=LogicalMemory()
        tip=m.tip
        with self.assertRaises(ValueError):m.cycle(("Q",3))
        self.assertEqual(m.tip,tip)
    def test_46_invalid_qubit_preflight(self):
        m=LogicalMemory()
        with self.assertRaises(ValueError):m.cycle(("Y",9))
        self.assertEqual(m.epoch,0)
    def test_47_incomplete_j_hook_prevents_new_round(self):
        m=LogicalMemory();m.advance()
        with self.assertRaises(ValueError):m.cycle(("X",0))
    def test_48_stale_pin_holds(self):
        m=LogicalMemory();pin=m.pin()
        m.cycle(("X",2))
        self.assertEqual(m.verify_memory(pin),"HOLD_PIN_MISMATCH")
    def test_49_tampered_round_receipt_rejected(self):
        m=LogicalMemory();m.cycle(("Y",3))
        receipt=next(r for r in m.records if r["action"]=="ROUND_QUALIFIED")
        receipt["parameters"]["epoch"]=999
        with self.assertRaises(ValueError):m.verify_memory()
    def test_50_epoch_history_monotonic(self):
        m=LogicalMemory()
        for i in range(9):m.cycle((("X","Y","Z")[i%3],i))
        self.assertEqual(m.qualified_epochs,list(range(1,10)))
        self.assertEqual(m.verify_memory(),"MATCH_LOGICAL_MEMORY")


def trial_noise(rng,p):
    """Independent Pauli faults on each of nine qubits. I with probability 1-p."""
    if type(p) not in (int,float) or not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("invalid physical error probability")
    return tuple((rng.choice(("X","Y","Z")),q) for q in range(N) if rng.random()<p)

def correctable_probability(p):
    if type(p) not in (int,float) or not math.isfinite(p) or not 0<=p<=1:
        raise ValueError("invalid physical error probability")
    return (1-p)**N + N*p*(1-p)**(N-1)

def run_trial(reference,errors):
    """Compare exact encoded-state fidelity before and after ideal syndrome correction.
    Multi-fault outcomes are OUTSIDE the guaranteed one-error regime, regardless
    of occasional accidental correctability or syndrome agreement.
    """
    reference=validate(reference)
    if not isinstance(errors,(tuple,list)) or any(
       not isinstance(f,(tuple,list)) or len(f)!=2 or f[0] not in ("X","Y","Z")
       or type(f[1]) is not int or not 0<=f[1]<N for f in errors):
        raise ValueError("invalid error sequence")
    if len({q for _,q in errors}) != len(errors):
        raise ValueError("at most one Pauli per qubit")
    observed=reference.copy()
    for kind,q in errors: observed=pauli(observed,kind,q)
    before=fidelity(reference,observed)
    try:
        repaired,syn,fix=repair(observed)
        after=fidelity(reference,repaired)
    except ValueError:
        syn,fix,after=None,None,None
    scope="QUALIFIED_0_OR_1" if len(errors)<=1 else "HOLD_MULTI_FAULT"
    if scope=="QUALIFIED_0_OR_1" and (after is None or after<1-1e-10):
        raise AssertionError("Shor one-fault guarantee violated")
    return {"errors":[list(f) for f in errors],"weight":len(errors),
            "scope":scope,"fidelity_before":round(before,12),
            "fidelity_after":None if after is None else round(after,12),
            "syndrome":None if syn is None else list(syn),
            "correction":None if fix is None else list(fix)}

class StochasticCensus:
    """Independent, reset-to-same-logical-state Monte Carlo trials.
    This is NOT a continuous noisy quantum memory lifetime model.
    """
    def __init__(self,alpha=1,beta=1j):
        self.original=logical(alpha,beta)
        self.tip="0"*64
        self.history=[]
        self.authorized_highwater=0
        self.append("SEED",{"original_digest":state_digest(self.original)})
    def append(self,action,payload):
        receipt={"protocol":PROTOCOL,"index":len(self.history),"previous":self.tip,
                 "action":action,"payload":payload}
        self.tip=digest(receipt)
        self.history.append(receipt)
    def evaluate(self,p,shots=200,seed=11):
        if type(shots) is not int or not 1<=shots<=10000:
            raise ValueError("invalid number of trials")
        if type(seed) is not int or isinstance(seed,bool):
            raise ValueError("invalid random seed")
        correctable_probability(p)
        rng=random.Random(seed)
        start=len(self.history)
        counts={"no_error":0,"single_fault":0,"multi_fault":0,
                "baseline_infidelity":0,"qualified_post_infidelity":0,
                "multi_post_infidelity":0,"multi_undecodable":0}
        for i in range(shots):
            result=run_trial(self.original,trial_noise(rng,p))
            w=result["weight"]
            if w==0:counts["no_error"]+=1
            elif w==1:counts["single_fault"]+=1
            else:counts["multi_fault"]+=1
            if result["fidelity_before"]<1-1e-10:
                counts["baseline_infidelity"]+=1
            if w<=1 and result["fidelity_after"] is not None and result["fidelity_after"]<1-1e-10:
                counts["qualified_post_infidelity"]+=1
            if w>1 and result["fidelity_after"] is None:
                counts["multi_undecodable"]+=1
            elif w>1 and result["fidelity_after"]<1-1e-10:
                counts["multi_post_infidelity"]+=1
            self.append("TRIAL",{"trial":i,"p":float(p),"seed":seed,"result":result})
        summary={"shots":shots,"p":float(p),"seed":seed,"counts":counts,
                 "theoretical_zero_or_one":round(correctable_probability(p),12),
                 "baseline_encoded_infidelity_rate":counts["baseline_infidelity"]/shots,
                 "out_of_scope_multifault_rate":counts["multi_fault"]/shots,
                 "qualified_failure_count":counts["qualified_post_infidelity"]}
        self.append("SUMMARY",summary)
        assert len(self.history)==start+shots+1
        return summary
    def pin(self):
        return len(self.history),self.tip
    def verify(self,pin=None):
        previous="0"*64
        for i,receipt in enumerate(self.history):
            if receipt["protocol"]!=PROTOCOL or receipt["index"]!=i or receipt["previous"]!=previous:
                raise ValueError("broken stochastic receipt chain")
            previous=digest(receipt)
        if previous!=self.tip:raise ValueError("tip mismatch")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"

class StochasticQualification(unittest.TestCase):
    def setUp(self):
        self.psi=logical(1,1j)
    def test_51_probability_zero(self):self.assertAlmostEqual(correctable_probability(0),1)
    def test_52_probability_one(self):self.assertAlmostEqual(correctable_probability(1),0)
    def test_53_probability_mid(self):self.assertAlmostEqual(correctable_probability(.1),(.9**9)+9*.1*(.9**8))
    def test_54_invalid_probability(self):
        with self.assertRaises(ValueError):trial_noise(random.Random(1),-0.01)
    def test_55_invalid_probability_nan(self):
        with self.assertRaises(ValueError):correctable_probability(float("nan"))
    def test_56_seeded_noise_repeatability(self):
        self.assertEqual(trial_noise(random.Random(6),.4),trial_noise(random.Random(6),.4))
    def test_57_no_noise(self):
        self.assertEqual(trial_noise(random.Random(3),0),())
    def test_58_full_noise(self):
        self.assertEqual(len(trial_noise(random.Random(4),1)),9)
    def test_59_no_error_fidelity(self):
        r=run_trial(self.psi,())
        self.assertEqual((r["fidelity_before"],r["fidelity_after"]),(1,1))
    def test_60_all_single_errors_qualified(self):
        for kind in ("X","Y","Z"):
            for q in range(N):
                r=run_trial(self.psi,((kind,q),))
                self.assertEqual(r["scope"],"QUALIFIED_0_OR_1")
                self.assertAlmostEqual(r["fidelity_after"],1)
    def test_61_multiple_faults_hold(self):
        r=run_trial(self.psi,(("X",0),("X",1)))
        self.assertEqual(r["scope"],"HOLD_MULTI_FAULT")
    def test_62_invalid_same_qubit_double_fault(self):
        with self.assertRaises(ValueError):run_trial(self.psi,(("X",0),("Y",0)))
    def test_63_zero_rate(self):
        c=StochasticCensus().evaluate(0,25,1)
        self.assertEqual(c["counts"]["no_error"],25)
        self.assertEqual(c["qualified_failure_count"],0)
    def test_64_high_noise_multi_fault(self):
        c=StochasticCensus().evaluate(.5,150,1)
        self.assertGreater(c["counts"]["multi_fault"],c["counts"]["single_fault"])
    def test_65_qualification_guarantee(self):
        c=StochasticCensus().evaluate(.07,200,4)
        self.assertEqual(c["qualified_failure_count"],0)
    def test_66_empirical_bound_calibration(self):
        c=StochasticCensus().evaluate(.07,1000,17)
        actual=(c["counts"]["no_error"]+c["counts"]["single_fault"])/1000
        self.assertLess(abs(actual-c["theoretical_zero_or_one"]),.075)
    def test_67_deterministic_summary(self):
        a=StochasticCensus().evaluate(.07,80,19)
        b=StochasticCensus().evaluate(.07,80,19)
        self.assertEqual(a,b)
    def test_68_receipt_count(self):
        c=StochasticCensus();c.evaluate(.04,50,5)
        self.assertEqual(len(c.history),52)
        self.assertEqual(c.verify(),"MATCH_LOCAL_CHAIN")
    def test_69_pin_mismatch(self):
        c=StochasticCensus();pin=c.pin();c.evaluate(.03,10,1)
        self.assertEqual(c.verify(pin),"HOLD_PIN_MISMATCH")
    def test_70_tamper_rejected(self):
        c=StochasticCensus();c.evaluate(.03,10,2)
        c.history[1]["payload"]["result"]["weight"]=8
        with self.assertRaises(ValueError):c.verify()
    def test_71_no_authority_promotion(self):
        c=StochasticCensus();c.evaluate(.2,40,2)
        self.assertEqual(c.authorized_highwater,0)
    def test_72_no_multifault_claim_as_qualified(self):
        c=StochasticCensus();c.evaluate(.65,60,2)
        for row in c.history:
            if row["action"]=="TRIAL" and row["payload"]["result"]["weight"]>1:
                self.assertEqual(row["payload"]["result"]["scope"],"HOLD_MULTI_FAULT")
    def test_73_reject_zero_shots(self):
        with self.assertRaises(ValueError):StochasticCensus().evaluate(.1,0,1)
    def test_74_reject_seed_float(self):
        with self.assertRaises(ValueError):StochasticCensus().evaluate(.1,10,1.5)

if __name__=="__main__":
    unittest.main()
