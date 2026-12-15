"""SELF-BOUND-080 — Two-qubit Pauli tomography and temporal records.

Simulation, not an experimental characterization of quantum hardware.
An Einstein-Rosen tunnel is a graph label, not a spacetime solution.
"""
import hashlib, json, math, random, unittest
import numpy as np

PROTOCOL="SELF-BOUND-080/TOMOGRAPHY-1"
PAULI={
    "I":np.eye(2,dtype=complex),
    "X":np.array([[0,1],[1,0]],dtype=complex),
    "Y":np.array([[0,-1j],[1j,0]],dtype=complex),
    "Z":np.array([[1,0],[0,-1]],dtype=complex)
}
BASES=("X","Y","Z")
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")
def density(state):
    v=np.asarray(state,dtype=complex)
    if v.shape!=(4,) or not np.all(np.isfinite(v)):raise ValueError("invalid amplitudes")
    n=np.linalg.norm(v)
    if n==0:raise ValueError("zero amplitudes")
    v=v/n
    return np.outer(v,v.conj())
def bell():
    return np.array([1.,0.,0.,1.],complex)/math.sqrt(2)
def singlet():
    return np.array([0.,1.,-1.,0.],complex)/math.sqrt(2)
def product():
    return np.array([1.,0.,0.,0.],complex)
def operator(a,b):
    return np.kron(PAULI[a],PAULI[b])
def expectation(rho,a,b):
    rho=np.asarray(rho,dtype=complex)
    if rho.shape!=(4,4) or not np.all(np.isfinite(rho)):raise ValueError("invalid density shape")
    value=np.trace(rho@operator(a,b))
    if abs(value.imag)>1e-9:raise ValueError("non-Hermitian expectation")
    return float(value.real)
def born_joint(rho,a,b):
    if a not in BASES or b not in BASES:raise ValueError("invalid tomography basis")
    out={}
    for s in (-1,1):
        for t in (-1,1):
            projector=np.kron((PAULI["I"]+s*PAULI[a])/2,(PAULI["I"]+t*PAULI[b])/2)
            probability=float(np.trace(rho@projector).real)
            if probability < -1e-9:raise ValueError("invalid quantum probability")
            out[(s,t)]=max(0.,probability)
    total=sum(out.values())
    return {k:v/total for k,v in out.items()}
def sample_joint(dist,shots,rng):
    if type(shots) is not int or not 1<=shots<=100000:raise ValueError("invalid shot count")
    counts={(s,t):0 for s in (-1,1) for t in (-1,1)}
    for _ in range(shots):
        u=rng.random();total=0.
        for pair,prob in dist.items():
            total+=prob
            if u<total:
                counts[pair]+=1
                break
        else:
            counts[(1,1)]+=1
    return counts
def exact_statistics(rho):
    return {(a,b):born_joint(rho,a,b) for a in BASES for b in BASES}
def sampled_statistics(rho,shots=4000,seed=17):
    rng=random.Random(seed)
    return {pair:{k:float(v) for k,v in sample_joint(d,shots,rng).items()}
            for pair,d in exact_statistics(rho).items()}
def reconstruct(stats):
    if set(stats)!={(a,b) for a in BASES for b in BASES}:
        raise ValueError("nine basis pairs required")
    data={}
    for pair,out in stats.items():
        if set(out)!={(s,t) for s in (-1,1) for t in (-1,1)}:
            raise ValueError("missing outcomes")
        total=sum(out.values())
        if total<=0 or any(not math.isfinite(x) or x<0 for x in out.values()):
            raise ValueError("invalid counts")
        p={k:v/total for k,v in out.items()}
        a,b=pair
        data[a,b]=sum(s*t*p[s,t] for s,t in p)
        data[a,"I"]=sum(s*p[s,t] for s,t in p)
        data["I",b]=sum(t*p[s,t] for s,t in p)
    coefficients={("I","I"):1.}
    for a in BASES:
        coefficients[a,"I"]=sum(data[a,"I"] for b in BASES)/3.
    for b in BASES:
        coefficients["I",b]=sum(data["I",b] for a in BASES)/3.
    for a in BASES:
        for b in BASES:coefficients[a,b]=data[a,b]
    raw=sum((value*operator(a,b) for (a,b),value in coefficients.items()),
            np.zeros((4,4),complex))/4.
    return (raw+raw.conj().T)/2
def physical_projection(raw):
    raw=np.asarray(raw,dtype=complex)
    if raw.shape!=(4,4) or not np.all(np.isfinite(raw)):raise ValueError("invalid matrix")
    h=(raw+raw.conj().T)/2
    eigenvalues,vectors=np.linalg.eigh(h)
    positive=np.maximum(eigenvalues,0.)
    if sum(positive)<=0:raise ValueError("no positive eigenvalues")
    projected=(vectors*positive)@vectors.conj().T/sum(positive)
    return projected, float(min(eigenvalues))
def fidelity_pure(psi,rho):
    p=np.asarray(psi,dtype=complex)
    p=p/np.linalg.norm(p)
    return float(np.real(np.vdot(p,rho@p)))
def concurrence_pure(psi):
    p=np.asarray(psi,dtype=complex)
    p=p/np.linalg.norm(p)
    return float(min(1.,2*abs(p[0]*p[3]-p[1]*p[2])))
def digest(record):
    return hashlib.sha256(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def packed_matrix(rho):
    return [[[round(float(z.real),12),round(float(z.imag),12)] for z in row] for row in rho]
class TomographyLedger:
    def __init__(self):
        self.stage="MANDELBROT";self.records=[];self.tip="0"*64;self.authorized_highwater=0
        self.append("PREPARE",None)
    def append(self,action,payload):
        r={"protocol":PROTOCOL,"index":len(self.records),"previous":self.tip,"stage":self.stage,
           "action":action,"payload":payload}
        self.tip=digest(r);self.records.append(r)
        return r
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        self.append("TRAVERSE",None)
    def observe(self,psi,shots=4000,seed=17):
        exact=density(psi)
        stats=sampled_statistics(exact,shots,seed)
        raw=reconstruct(stats)
        projected,negative=physical_projection(raw)
        payload={"shots_per_basis":shots,"seed":seed,
                 "raw_min_eigenvalue":negative,"rho":packed_matrix(projected),
                 "statistics":{a+b:[[s,t,int(v)] for (s,t),v in counts.items()] for (a,b),counts in stats.items()}}
        self.append("TOMOGRAPHY",payload)
        return projected
    def pin(self):return len(self.records),self.tip
    def verify(self,pin=None):
        prev="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["index"]!=i or r["previous"]!=prev:
                raise ValueError("broken temporal chain")
            prev=digest(r)
        if prev!=self.tip:raise ValueError("tip mismatch")
        return "HOLD_PIN_MISMATCH" if pin is not None and self.pin()!=pin else "MATCH_LOCAL_CHAIN"
class Tests(unittest.TestCase):
    def test_01_bell_norm(self):self.assertAlmostEqual(np.linalg.norm(bell()),1)
    def test_02_singlet_norm(self):self.assertAlmostEqual(np.linalg.norm(singlet()),1)
    def test_03_bad_state(self):
        with self.assertRaises(ValueError):density([1,0])
    def test_04_zero_state(self):
        with self.assertRaises(ValueError):density([0,0,0,0])
    def test_05_trace(self):self.assertAlmostEqual(np.trace(density(bell())).real,1)
    def test_06_purity(self):self.assertAlmostEqual(np.trace(density(bell())@density(bell())).real,1)
    def test_07_bell_zz(self):self.assertAlmostEqual(expectation(density(bell()),"Z","Z"),1)
    def test_08_bell_xx(self):self.assertAlmostEqual(expectation(density(bell()),"X","X"),1)
    def test_09_bell_yy(self):self.assertAlmostEqual(expectation(density(bell()),"Y","Y"),-1)
    def test_10_singlet_zz(self):self.assertAlmostEqual(expectation(density(singlet()),"Z","Z"),-1)
    def test_11_product_zz(self):self.assertAlmostEqual(expectation(density(product()),"Z","Z"),1)
    def test_12_bell_local_z(self):self.assertAlmostEqual(expectation(density(bell()),"Z","I"),0)
    def test_13_joint_normalization(self):self.assertAlmostEqual(sum(born_joint(density(bell()),"X","Y").values()),1)
    def test_14_joint_nonnegative(self):self.assertTrue(all(v>=0 for v in born_joint(density(bell()),"Z","Z").values()))
    def test_15_bad_basis(self):
        with self.assertRaises(ValueError):born_joint(density(bell()),"Q","Z")
    def test_16_exact_reconstruction_bell(self):
        raw=reconstruct(exact_statistics(density(bell())))
        self.assertTrue(np.allclose(raw,density(bell()),atol=1e-12))
    def test_17_exact_reconstruction_singlet(self):
        self.assertTrue(np.allclose(reconstruct(exact_statistics(density(singlet()))),density(singlet()),atol=1e-12))
    def test_18_exact_reconstruction_product(self):
        self.assertTrue(np.allclose(reconstruct(exact_statistics(density(product()))),density(product()),atol=1e-12))
    def test_19_missing_setting(self):
        data=exact_statistics(density(bell()));del data["X","X"]
        with self.assertRaises(ValueError):reconstruct(data)
    def test_20_raw_trace(self):self.assertAlmostEqual(np.trace(reconstruct(exact_statistics(density(bell())))).real,1)
    def test_21_raw_hermitian(self):
        x=reconstruct(exact_statistics(density(bell())))
        self.assertTrue(np.allclose(x,x.conj().T))
    def test_22_sampled_fidelity(self):
        rho,_=physical_projection(reconstruct(sampled_statistics(density(bell()),4000,42)))
        self.assertGreater(fidelity_pure(bell(),rho),.94)
    def test_23_projection_psd(self):
        rho,_=physical_projection(reconstruct(sampled_statistics(density(bell()),3000,42)))
        self.assertGreaterEqual(float(min(np.linalg.eigvalsh(rho))),-1e-12)
    def test_24_projection_trace(self):
        rho,_=physical_projection(reconstruct(sampled_statistics(density(bell()),3000,42)))
        self.assertAlmostEqual(np.trace(rho).real,1)
    def test_25_bell_concurrence(self):self.assertAlmostEqual(concurrence_pure(bell()),1)
    def test_26_product_concurrence(self):self.assertAlmostEqual(concurrence_pure(product()),0)
    def test_27_reproducible_counts(self):
        rho=density(bell())
        self.assertEqual(sampled_statistics(rho,40,9),sampled_statistics(rho,40,9))
    def test_28_jhook_cycle(self):
        ledger=TomographyLedger()
        for _ in range(5):ledger.advance()
        self.assertEqual(ledger.stage,"MANDELBROT")
    def test_29_receipt(self):
        ledger=TomographyLedger();ledger.observe(bell(),100,3)
        self.assertEqual(ledger.records[-1]["action"],"TOMOGRAPHY")
        self.assertEqual(ledger.verify(),"MATCH_LOCAL_CHAIN")
    def test_30_no_authority(self):
        ledger=TomographyLedger();ledger.observe(bell(),100,3)
        self.assertEqual(ledger.authorized_highwater,0)
    def test_31_chain_tamper(self):
        ledger=TomographyLedger();ledger.observe(bell(),100,3)
        ledger.records[1]["payload"]["seed"]=777
        with self.assertRaises(ValueError):ledger.verify()
    def test_32_stale_pin(self):
        ledger=TomographyLedger();pin=ledger.pin();ledger.advance()
        self.assertEqual(ledger.verify(pin),"HOLD_PIN_MISMATCH")
if __name__=="__main__":unittest.main()
