"""SELF-BOUND-078 — Quantum Measurement Boundary.

Deterministic two-qubit numerical simulator; no physical quantum measurements.
All 'Einstein–Rosen' and J-hook references are conceptual graph labels.
"""
import cmath
import hashlib
import json
import math
import random
import unittest

PROTOCOL = "SELF-BOUND-078/MEASUREMENT-1"
PATH = ("MANDELBROT", "JULIA", "ER_TUNNEL", "J_HOOK", "ORIGIN_0", "MANDELBROT")

def normalized(state):
    if len(state) != 4:
        raise ValueError("expected four amplitudes")
    vals = [complex(v) for v in state]
    if any(not math.isfinite(z.real) or not math.isfinite(z.imag) for z in vals):
        raise ValueError("nonfinite amplitude")
    magnitude = math.sqrt(sum(abs(z) ** 2 for z in vals))
    if magnitude == 0:
        raise ValueError("zero vector")
    return tuple(z / magnitude for z in vals)

def bell():
    v = 1 / math.sqrt(2)
    return (v, 0j, 0j, v)

def product(a, b):
    if len(a) != 2 or len(b) != 2:
        raise ValueError("expected qubits")
    return normalized([x*y for x in a for y in b])

def probs(state):
    return tuple(abs(z)**2 for z in normalized(state))

def concurrence(state):
    a,b,c,d = normalized(state)
    return min(1.,2*abs(a*d-b*c))

def reduced_A(state):
    a,b,c,d=normalized(state)
    return ((abs(a)**2+abs(b)**2,a*c.conjugate()+b*d.conjugate()),
            (c*a.conjugate()+d*b.conjugate(),abs(c)**2+abs(d)**2))

def purity(state):
    r=reduced_A(state)
    return sum(abs(r[i][j])**2 for i in range(2) for j in range(2))

def marginal(state, qubit):
    if qubit not in (0,1) or type(qubit) is not int:
        raise ValueError("invalid subsystem")
    p=probs(state)
    return (p[0]+p[1],p[2]+p[3]) if qubit==0 else (p[0]+p[2],p[1]+p[3])

def measure(state, qubit, draw):
    """Projective computational-basis measurement: explicit uniform draw [0,1)."""
    if type(draw) not in (int,float) or not math.isfinite(draw) or not 0 <= draw < 1:
        raise ValueError("invalid random draw")
    psi=normalized(state)
    m=marginal(psi,qubit)
    outcome=0 if draw<m[0] else 1
    support=tuple(i for i in range(4) if (i>>(1-qubit))&1==outcome)
    p=m[outcome]
    if p<=0:
        raise ValueError("zero-probability outcome")
    collapsed=tuple(psi[i]/math.sqrt(p) if i in support else 0j for i in range(4))
    return outcome,normalized(collapsed),p

def local_phase(state,theta,qubit=1):
    if type(theta) not in (float,int) or not math.isfinite(theta) or qubit not in (0,1):
        raise ValueError("invalid phase")
    u=cmath.exp(1j*theta)
    return normalized([a*(u if ((i>>(1-qubit))&1) else 1) for i,a in enumerate(state)])

def encode_state(state):
    return [[float(z.real),float(z.imag)] for z in normalized(state)]

def digest(record):
    raw=json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()

class MeasurementLedger:
    def __init__(self, initial):
        self.initial=normalized(initial)
        self.state=self.initial
        self.stage="MANDELBROT"
        self.records=[]
        self.tip="0"*64
        self.highwater=0  # not mutable by traversal or measurement
        self._record("PREPARE",None,None,None)
    def _record(self,action,qubit,outcome,draw):
        item={"protocol":PROTOCOL,"sequence":len(self.records),"previous":self.tip,
              "stage":self.stage,"action":action,"qubit":qubit,"outcome":outcome,
              "draw":draw,"amplitudes":encode_state(self.state)}
        self.tip=digest(item)
        self.records.append(item)
        return item
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        return self._record("TRAVERSE",None,None,None)
    def observe(self,qubit,draw):
        outcome,collapsed,_=measure(self.state,qubit,draw)
        self.state=collapsed
        self._record("MEASURE",qubit,outcome,draw)
        return outcome
    def verify(self,pin=None):
        old="0"*64
        for i,item in enumerate(self.records):
            if item["protocol"]!=PROTOCOL or item["sequence"]!=i or item["previous"]!=old:
                raise ValueError("broken ledger")
            old=digest(item)
        if old!=self.tip:raise ValueError("tip mismatch")
        if pin is not None and (len(self.records),self.tip)!=pin:
            return "HOLD_PIN_MISMATCH"
        return "MATCH_LOCAL_CHAIN"
    def pin(self):return (len(self.records),self.tip)

def simulate_bell(shots,seed=42):
    if type(shots)!=int or shots<=0 or shots>100000:
        raise ValueError("invalid shot count")
    rng=random.Random(seed)
    counts={(0,0):0,(0,1):0,(1,0):0,(1,1):0}
    for _ in range(shots):
        a,state,_=measure(bell(),0,rng.random())
        b,_,_=measure(state,1,rng.random())
        counts[a,b]+=1
    return counts

class Tests(unittest.TestCase):
    def test_01_normalization(self):self.assertAlmostEqual(sum(probs(bell())),1)
    def test_02_bad_state(self):
        with self.assertRaises(ValueError):normalized([1,2])
    def test_03_zero(self):
        with self.assertRaises(ValueError):normalized([0,0,0,0])
    def test_04_bell_concurrence(self):self.assertAlmostEqual(concurrence(bell()),1)
    def test_05_product_concurrence(self):self.assertAlmostEqual(concurrence(product((1,0),(0,1))),0)
    def test_06_bell_purity(self):self.assertAlmostEqual(purity(bell()),.5)
    def test_07_product_purity(self):self.assertAlmostEqual(purity(product((1,0),(0,1))),1)
    def test_08_bell_marginal_A(self):
        for p in marginal(bell(),0):self.assertAlmostEqual(p,.5)
    def test_09_bell_marginal_B(self):
        for p in marginal(bell(),1):self.assertAlmostEqual(p,.5)
    def test_10_bell_outcome_zero(self):
        a,s,p=measure(bell(),0,.1)
        self.assertEqual(a,0);self.assertEqual(probs(s),(1.,0.,0.,0.));self.assertAlmostEqual(p,.5)
    def test_11_bell_outcome_one(self):
        a,s,p=measure(bell(),0,.9)
        self.assertEqual(a,1);self.assertEqual(probs(s),(0.,0.,0.,1.));self.assertAlmostEqual(p,.5)
    def test_12_sequential_correlation(self):
        a,s,_=measure(bell(),0,.6)
        b,_,_=measure(s,1,.01)
        self.assertEqual((a,b),(1,1))
    def test_13_no_cross_outcomes(self):
        counts=simulate_bell(4000)
        self.assertEqual(counts[0,1]+counts[1,0],0)
    def test_14_rough_half_frequencies(self):
        counts=simulate_bell(4000)
        self.assertLess(abs(counts[0,0]/4000-.5),.035)
    def test_15_repeatability(self):self.assertEqual(simulate_bell(10,99),simulate_bell(10,99))
    def test_16_local_phase_preserves_concurrence(self):
        self.assertAlmostEqual(concurrence(local_phase(bell(),.8)),1)
    def test_17_local_phase_preserves_marginal(self):
        self.assertAlmostEqual(marginal(local_phase(bell(),.8),0)[0],.5)
        self.assertAlmostEqual(marginal(local_phase(bell(),.8),0)[1],.5)
    def test_18_bad_draw(self):
        with self.assertRaises(ValueError):measure(bell(),0,1.)
    def test_19_bad_subsystem(self):
        with self.assertRaises(ValueError):measure(bell(),2,.3)
    def test_20_measurement_destroys_entanglement(self):
        _,state,_=measure(bell(),0,.9)
        self.assertAlmostEqual(concurrence(state),0)
    def test_21_prepare_receipt(self):
        j=MeasurementLedger(bell())
        self.assertEqual(j.records[0]["action"],"PREPARE")
    def test_22_two_measurements(self):
        j=MeasurementLedger(bell())
        self.assertEqual(j.observe(0,.6),1)
        self.assertEqual(j.observe(1,.1),1)
        self.assertEqual(j.verify(),"MATCH_LOCAL_CHAIN")
    def test_23_j_hook_loop(self):
        j=MeasurementLedger(bell())
        for _ in range(5):j.advance()
        self.assertEqual(j.stage,"MANDELBROT")
        self.assertEqual(len(j.records),6)
    def test_24_measurement_no_custody_promotion(self):
        j=MeasurementLedger(bell())
        j.observe(0,.1)
        self.assertEqual(j.highwater,0)
    def test_25_tampering_detected(self):
        j=MeasurementLedger(bell())
        j.records[0]["stage"]="FAKE"
        with self.assertRaises(ValueError):j.verify()
    def test_26_external_pin(self):
        j=MeasurementLedger(bell())
        pin=j.pin();j.advance()
        self.assertEqual(j.verify(pin),"HOLD_PIN_MISMATCH")
    def test_27_no_signalling_marginal(self):
        before=marginal(bell(),0)
        after=marginal(local_phase(bell(),1.2,1),0)
        for x,y in zip(before,after):self.assertAlmostEqual(x,y)
    def test_28_invalid_probability(self):
        with self.assertRaises(ValueError):measure(bell(),0,float("nan"))
if __name__=="__main__":unittest.main()
