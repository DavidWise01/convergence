"""SELF-BOUND-081 — Density-matrix evolution and dephasing.

Two-qubit classical quantum-state simulator, with unsigned in-memory
hash-linked temporal receipts. ER_TUNNEL is a conceptual graph edge.
"""
import hashlib,json,math,unittest
import numpy as np
PROTOCOL="SELF-BOUND-081/DECOHERENCE-1"
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")
I=np.eye(2,dtype=complex)
Z=np.diag([1.,-1.]).astype(complex)
X=np.array([[0,1],[1,0]],complex)
ZZ=np.kron(I,Z)
XX=np.kron(X,X)
def state(vector):
    v=np.asarray(vector,dtype=complex)
    if v.shape!=(4,) or not np.all(np.isfinite(v)):raise ValueError("invalid state")
    n=np.linalg.norm(v)
    if n==0:raise ValueError("zero norm")
    v=v/n
    return np.outer(v,v.conj())
def bell():
    return state([1,0,0,1])
def product():
    return state([1,0,0,0])
def validate(rho):
    r=np.asarray(rho,dtype=complex)
    if r.shape!=(4,4) or not np.all(np.isfinite(r)) or not np.allclose(r,r.conj().T,atol=1e-10) or not np.isclose(np.trace(r),1,atol=1e-10) or min(np.linalg.eigvalsh(r)) < -1e-10:
        raise ValueError("invalid density matrix")
    return r
def purity(rho):
    r=validate(rho)
    return float(np.trace(r@r).real)
def fidelity_bell(rho):
    r=validate(rho); b=bell()
    return float(np.trace(b@r).real)
def expectation(rho,obs):
    return float(np.trace(validate(rho)@obs).real)
def phase_unitary(theta):
    if type(theta) not in (int,float) or not math.isfinite(theta):raise ValueError("invalid phase")
    return np.kron(I,np.diag([1.,np.exp(1j*theta)]))
def evolve(rho,theta):
    r=validate(rho);u=phase_unitary(theta)
    return validate(u@r@u.conj().T)
def dephase(rho,p):
    if type(p) not in (float,int) or not math.isfinite(p) or not 0<=p<=.5:
        raise ValueError("invalid dephasing strength")
    r=validate(rho)
    return validate((1-p)*r+p*ZZ@r@ZZ)
def partial_transpose_B(rho):
    r=validate(rho).reshape(2,2,2,2)
    return r.transpose(0,3,2,1).reshape(4,4)
def negativity(rho):
    eigenvalues=np.linalg.eigvalsh(partial_transpose_B(rho))
    return max(0.,float(sum(abs(x) for x in eigenvalues if x<0)))
def bell_concurrence_after_dephasing(p):
    return max(0.,1-2*p)
def chsh_maximum_bell_dephasing(p):
    # Horodecki criterion for Bell phase-flip family:
    # correlation singular values (1, |1-2p|, |1-2p|)
    q=abs(1-2*p)
    return 2*math.sqrt(1+q*q)
def packed(rho):
    return [[[round(float(z.real),12),round(float(z.imag),12)] for z in row] for row in validate(rho)]
def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
class EvolutionLedger:
    def __init__(self,initial=None):
        self.rho=validate(bell() if initial is None else initial).copy()
        self.stage="MANDELBROT";self.receipts=[];self.tip="0"*64
        self.authorized_highwater=0
        self.append("PREPARE",{})
    def append(self,action,params):
        row={"protocol":PROTOCOL,"index":len(self.receipts),"previous":self.tip,
             "stage":self.stage,"action":action,"params":params,
             "rho":packed(self.rho),"purity":round(purity(self.rho),12),
             "negativity":round(negativity(self.rho),12)}
        self.tip=digest(row);self.receipts.append(row)
        return row
    def phase(self,theta):
        self.rho=evolve(self.rho,theta)
        return self.append("UNITARY",{"theta":theta})
    def noise(self,p):
        self.rho=dephase(self.rho,p)
        return self.append("DEPHASE",{"p":p})
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        return self.append("TRAVERSE",{})
    def pin(self):return len(self.receipts),self.tip
    def verify(self,pin=None):
        previous="0"*64
        for i,row in enumerate(self.receipts):
            if row["protocol"]!=PROTOCOL or row["index"]!=i or row["previous"]!=previous:raise ValueError("corrupt chain")
            previous=digest(row)
        if previous!=self.tip:raise ValueError("incorrect chain tip")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"
class Qualification(unittest.TestCase):
    def test_01_bell_trace(self):self.assertAlmostEqual(np.trace(bell()).real,1)
    def test_02_bell_purity(self):self.assertAlmostEqual(purity(bell()),1)
    def test_03_bell_negativity(self):self.assertAlmostEqual(negativity(bell()),.5)
    def test_04_product_negativity(self):self.assertAlmostEqual(negativity(product()),0)
    def test_05_bell_fidelity(self):self.assertAlmostEqual(fidelity_bell(bell()),1)
    def test_06_bad_state_shape(self):
        with self.assertRaises(ValueError):state([1,0])
    def test_07_zero_state(self):
        with self.assertRaises(ValueError):state([0,0,0,0])
    def test_08_unitary_trace(self):self.assertAlmostEqual(np.trace(evolve(bell(),.6)).real,1)
    def test_09_unitary_purity(self):self.assertAlmostEqual(purity(evolve(bell(),.6)),1)
    def test_10_unitary_negativity(self):self.assertAlmostEqual(negativity(evolve(bell(),.6)),.5)
    def test_11_unitary_inverse(self):self.assertTrue(np.allclose(evolve(evolve(bell(),.6),-.6),bell()))
    def test_12_invalid_phase(self):
        with self.assertRaises(ValueError):evolve(bell(),float("inf"))
    def test_13_no_noise(self):self.assertTrue(np.allclose(dephase(bell(),0),bell()))
    def test_14_full_phase_randomization(self):self.assertAlmostEqual(purity(dephase(bell(),.5)),.5)
    def test_15_half_dephasing_negativity(self):self.assertAlmostEqual(negativity(dephase(bell(),.5)),0)
    def test_16_half_dephasing_fidelity(self):self.assertAlmostEqual(fidelity_bell(dephase(bell(),.5)),.5)
    def test_17_intermediate_purity(self):self.assertAlmostEqual(purity(dephase(bell(),.25)),.625)
    def test_18_intermediate_negativity(self):self.assertAlmostEqual(negativity(dephase(bell(),.25)),.25)
    def test_19_intermediate_concurrence(self):self.assertAlmostEqual(bell_concurrence_after_dephasing(.25),.5)
    def test_20_zz_remains(self):self.assertAlmostEqual(expectation(dephase(bell(),.5),np.kron(Z,Z)),1)
    def test_21_xx_decreases(self):self.assertAlmostEqual(expectation(dephase(bell(),.25),XX),.5)
    def test_22_chsh_noiseless(self):self.assertAlmostEqual(chsh_maximum_bell_dephasing(0),2*math.sqrt(2))
    def test_23_chsh_fully_dephased(self):self.assertAlmostEqual(chsh_maximum_bell_dephasing(.5),2)
    def test_24_reject_negative_strength(self):
        with self.assertRaises(ValueError):dephase(bell(),-.1)
    def test_25_reject_large_strength(self):
        with self.assertRaises(ValueError):dephase(bell(),.6)
    def test_26_reject_nan_strength(self):
        with self.assertRaises(ValueError):dephase(bell(),float("nan"))
    def test_27_density_psd(self):self.assertGreaterEqual(float(np.min(np.linalg.eigvalsh(dephase(bell(),.27)))),-1e-10)
    def test_28_jhook_cycle(self):
        l=EvolutionLedger()
        for _ in range(5):l.advance()
        self.assertEqual(l.stage,"MANDELBROT")
    def test_29_retains_both_evolution_types(self):
        l=EvolutionLedger();l.phase(.4);l.noise(.3)
        self.assertEqual([r["action"] for r in l.receipts],["PREPARE","UNITARY","DEPHASE"])
        self.assertEqual(l.verify(),"MATCH_LOCAL_CHAIN")
    def test_30_no_custody_promotion(self):
        l=EvolutionLedger()
        for _ in range(8):l.advance();l.noise(.03)
        self.assertEqual(l.authorized_highwater,0)
    def test_31_tamper_reject(self):
        l=EvolutionLedger();l.noise(.3);l.receipts[1]["params"]["p"]=.2
        with self.assertRaises(ValueError):l.verify()
    def test_32_pin_detects_growth(self):
        l=EvolutionLedger();pin=l.pin();l.phase(.5)
        self.assertEqual(l.verify(pin),"HOLD_PIN_MISMATCH")
    def test_33_reject_nonhermitian(self):
        bad=bell();bad[0,1]=.2
        with self.assertRaises(ValueError):validate(bad)
    def test_34_reject_nonpsd(self):
        bad=np.diag([1.1,-.1,0,0]).astype(complex)
        with self.assertRaises(ValueError):validate(bad)
if __name__=="__main__":unittest.main()
