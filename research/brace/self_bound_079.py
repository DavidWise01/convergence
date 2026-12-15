"""SELF-BOUND-079 — Bell-CHSH correlation boundary.

Classical simulator of ideal spin-singlet Born probabilities, NOT an experiment.
The ER tunnel and J-hook are conceptual graph edges.
"""
import hashlib
import itertools
import json
import math
import random
import unittest

PROTOCOL="SELF-BOUND-079/CHSH-1"
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")
SETTINGS=(("ab",0.,math.pi/4),
          ("ab_prime",0.,-math.pi/4),
          ("a_prime_b",math.pi/2,math.pi/4),
          ("a_prime_b_prime",math.pi/2,-math.pi/4))
def angle(v):
    if type(v) not in (int,float) or not math.isfinite(v):
        raise ValueError("invalid detector angle")
    return float(v)
def singlet():
    q=1/math.sqrt(2)
    return (0j,complex(q),complex(-q),0j)
def norm2(state):
    return sum(abs(z)**2 for z in state)
def expected(a,b):
    return -math.cos(angle(a)-angle(b))
def probability(a,b,s,t):
    if s not in (-1,1) or t not in (-1,1) or type(s) is not int or type(t) is not int:
        raise ValueError("invalid binary outcomes")
    return (1+s*t*expected(a,b))/4
def distribution(a,b):
    return {(s,t):probability(a,b,s,t) for s in (-1,1) for t in (-1,1)}
def sample(a,b,rng):
    if not hasattr(rng,"random"):raise ValueError("random source missing")
    u=rng.random()
    if type(u) not in (int,float) or not math.isfinite(u) or not 0<=u<1:
        raise ValueError("invalid random draw")
    acc=0.
    for pair,p in distribution(a,b).items():
        acc+=p
        if u<acc:return pair
    return (1,1) # floating-point endpoint fallback, never returns impossible settings
def shots(a,b,n,seed=0):
    if type(n) is not int or not 1<=n<=100000:raise ValueError("invalid shot count")
    rng=random.Random(seed)
    counts={k:0 for k in distribution(a,b)}
    for _ in range(n):counts[sample(a,b,rng)]+=1
    return counts
def correlation(counts):
    total=sum(counts.values())
    if total==0 or any(v<0 or type(v) is not int for v in counts.values()):
        raise ValueError("invalid counts")
    return sum(s*t*n for (s,t),n in counts.items())/total
def theoretical_chsh():
    e=[expected(a,b) for _,a,b in SETTINGS]
    return e[0]+e[1]+e[2]-e[3]
def simulated_chsh(n=4000,seed=42):
    c={name:shots(a,b,n,seed+i*1009) for i,(name,a,b) in enumerate(SETTINGS)}
    e=[correlation(c[name]) for name,_,_ in SETTINGS]
    return e[0]+e[1]+e[2]-e[3],c
def deterministic_local_chsh(a0,a1,b0,b1):
    if any(type(v) is not int or v not in (-1,1) for v in (a0,a1,b0,b1)):
        raise ValueError("invalid predetermined values")
    return a0*b0+a0*b1+a1*b0-a1*b1
def digest(record):
    return hashlib.sha256(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
class TemporalLedger:
    def __init__(self):
        self.state="MANDELBROT";self.records=[];self.tip="0"*64;self.authorized_highwater=0
        self.append("ORIGIN",None)
    def append(self,action,payload):
        r={"protocol":PROTOCOL,"sequence":len(self.records),"previous":self.tip,
           "stage":self.state,"action":action,"payload":payload}
        self.tip=digest(r);self.records.append(r)
        return r
    def advance(self):
        self.state=PATH[PATH.index(self.state)+1]
        self.append("TRAVERSE",None)
        return self.state
    def observe_chsh(self,n=1000,seed=42):
        value,counts=simulated_chsh(n,seed)
        self.append("CHSH",{"S":value,"shots_per_setting":n,
                            "seed":seed,"settings":{name:[[s,t,k] for (s,t),k in cnt.items()]
                            for name,cnt in counts.items()}})
        return value
    def pin(self):return len(self.records),self.tip
    def verify(self,pin=None):
        prev="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["sequence"]!=i or r["previous"]!=prev:
                raise ValueError("corrupt chain")
            prev=digest(r)
        if prev!=self.tip:raise ValueError("tip mismatch")
        return "HOLD_PIN_MISMATCH" if pin is not None and self.pin()!=pin else "MATCH_LOCAL_CHAIN"
class Qualification(unittest.TestCase):
    def test_01_singlet_normalized(self):self.assertAlmostEqual(norm2(singlet()),1)
    def test_02_antisymmetric(self):self.assertAlmostEqual(singlet()[1],-singlet()[2])
    def test_03_anticorrelation(self):self.assertAlmostEqual(expected(0,0),-1)
    def test_04_orthogonal_angles(self):self.assertAlmostEqual(expected(0,math.pi/2),0)
    def test_05_parallel_outcomes(self):self.assertAlmostEqual(probability(0,0,1,1),0)
    def test_06_antiparallel_outcomes(self):self.assertAlmostEqual(probability(0,0,1,-1),.5)
    def test_07_total_probability(self):self.assertAlmostEqual(sum(distribution(.2,.7).values()),1)
    def test_08_A_marginal(self):
        d=distribution(.2,.7)
        for s in (-1,1):self.assertAlmostEqual(sum(d[s,t] for t in (-1,1)),.5)
    def test_09_B_marginal(self):
        d=distribution(.2,.7)
        for t in (-1,1):self.assertAlmostEqual(sum(d[s,t] for s in (-1,1)),.5)
    def test_10_theoretical_tsirelson(self):self.assertAlmostEqual(abs(theoretical_chsh()),2*math.sqrt(2))
    def test_11_theoretical_ab(self):self.assertAlmostEqual(expected(0,math.pi/4),-1/math.sqrt(2))
    def test_12_theoretical_ab_prime(self):self.assertAlmostEqual(expected(0,-math.pi/4),-1/math.sqrt(2))
    def test_13_theoretical_a_prime_b(self):self.assertAlmostEqual(expected(math.pi/2,math.pi/4),-1/math.sqrt(2))
    def test_14_theoretical_a_prime_b_prime(self):self.assertAlmostEqual(expected(math.pi/2,-math.pi/4),1/math.sqrt(2))
    def test_15_all_deterministic_local_bounds(self):
        for vals in itertools.product((-1,1),repeat=4):
            self.assertEqual(abs(deterministic_local_chsh(*vals)),2)
    def test_16_bad_local_value(self):
        with self.assertRaises(ValueError):deterministic_local_chsh(1,1,1,0)
    def test_17_bad_angle(self):
        with self.assertRaises(ValueError):distribution(float("nan"),0)
    def test_18_bad_outcome(self):
        with self.assertRaises(ValueError):probability(0,0,0,1)
    def test_19_invalid_shot_count(self):
        with self.assertRaises(ValueError):shots(0,0,0)
    def test_20_seeded_reproducibility(self):self.assertEqual(shots(.2,.6,200,17),shots(.2,.6,200,17))
    def test_21_perfect_anticorrelation_sample(self):
        c=shots(0,0,1000)
        self.assertEqual(c[1,1]+c[-1,-1],0)
    def test_22_counts_sum(self):self.assertEqual(sum(shots(.2,.7,500).values()),500)
    def test_23_statistical_chsh(self):
        s,_=simulated_chsh(4000,42)
        self.assertLess(abs(s-theoretical_chsh()),.15)
    def test_24_statistical_violation(self):
        s,_=simulated_chsh(4000,42)
        self.assertGreater(abs(s),2.5)
    def test_25_random_source_validation(self):
        class BadRandom:
            def random(self):return float("nan")
        with self.assertRaises(ValueError):sample(0,0,BadRandom())
    def test_26_ledger_initial(self):
        l=TemporalLedger();self.assertEqual(l.verify(),"MATCH_LOCAL_CHAIN")
    def test_27_j_hook_return(self):
        l=TemporalLedger()
        for _ in range(5):l.advance()
        self.assertEqual(l.state,"MANDELBROT")
        self.assertEqual(len(l.records),6)
    def test_28_measurement_receipt(self):
        l=TemporalLedger();l.observe_chsh(100,13)
        self.assertEqual(l.records[-1]["action"],"CHSH")
        self.assertEqual(l.verify(),"MATCH_LOCAL_CHAIN")
    def test_29_no_authority_promotion(self):
        l=TemporalLedger()
        for _ in range(3):l.observe_chsh(30,9)
        self.assertEqual(l.authorized_highwater,0)
    def test_30_pin_mismatch(self):
        l=TemporalLedger();pin=l.pin();l.advance()
        self.assertEqual(l.verify(pin),"HOLD_PIN_MISMATCH")
    def test_31_tamper_detection(self):
        l=TemporalLedger();l.observe_chsh(20,2)
        l.records[1]["payload"]["seed"]=999
        with self.assertRaises(ValueError):l.verify()
    def test_32_invalid_count(self):
        with self.assertRaises(ValueError):correlation({(1,1):-1})
if __name__=="__main__":unittest.main()
