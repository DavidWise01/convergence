"""SELF-BOUND-082: environmental dilation, local recovery and J-hook receipts.

Numerical three-system (two qubits + environment qubit) simulation, not
physical quantum hardware or an Einstein-Rosen spacetime implementation.
"""
import hashlib
import json
import math
import unittest
import numpy as np

PROTOCOL="SELF-BOUND-082/RECOVERY-1"
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")
I4=np.eye(4,dtype=complex)
Z=np.diag([1,-1]).astype(complex)
K=np.kron(np.eye(2,dtype=complex),Z)

def pure(v):
    x=np.asarray(v,dtype=complex)
    if x.shape!=(4,) or not np.all(np.isfinite(x)):raise ValueError("invalid pure state")
    n=np.linalg.norm(x)
    if n==0:raise ValueError("zero vector")
    return x/n

def bell():
    return pure([1,0,0,1])

def density(psi):
    x=pure(psi)
    return np.outer(x,x.conj())

def validate(rho):
    r=np.asarray(rho,dtype=complex)
    if r.shape!=(4,4) or not np.all(np.isfinite(r)) or not np.allclose(r,r.conj().T,atol=1e-10) or not np.isclose(np.trace(r),1,atol=1e-10):
        raise ValueError("invalid density matrix")
    if min(np.linalg.eigvalsh(r)) < -1e-10:raise ValueError("not positive")
    return r

def strength(p):
    if type(p) not in (int,float) or not math.isfinite(p) or not 0<=p<=1:
        raise ValueError("invalid environment coupling")
    return float(p)

def dilation(p):
    p=strength(p)
    a=math.sqrt(1-p)
    b=math.sqrt(p)
    return np.block([[a*I4,-b*K],[b*K,a*I4]])

def joint_state(psi,p):
    x=pure(psi)
    initial=np.concatenate((x,np.zeros(4,complex)))
    return dilation(p)@initial

def reduced_system(joint):
    v=np.asarray(joint,dtype=complex)
    if v.shape!=(8,) or not np.all(np.isfinite(v)) or not np.isclose(np.vdot(v,v).real,1,atol=1e-10):
        raise ValueError("invalid joint state")
    a,b=v[:4],v[4:]
    return validate(np.outer(a,a.conj())+np.outer(b,b.conj()))

def dephase(rho,p):
    r=validate(rho)
    p=strength(p)
    return validate((1-p)*r+p*K@r@K)

def reverse_joint(joint,p):
    return dilation(p).conj().T@joint

def phase(theta):
    if type(theta) not in (float,int) or not math.isfinite(theta):
        raise ValueError("invalid unitary angle")
    return np.kron(np.eye(2),np.diag([1,complex(math.cos(theta),math.sin(theta))]))

def unitary(rho,u):
    r=validate(rho)
    u=np.asarray(u,dtype=complex)
    if u.shape!=(4,4) or not np.allclose(u.conj().T@u,I4):
        raise ValueError("nonunitary")
    return validate(u@r@u.conj().T)

def purity(rho):
    r=validate(rho)
    return float(np.trace(r@r).real)

def bell_fidelity(rho):
    x=bell()
    return float(np.real(np.vdot(x,validate(rho)@x)))

def negativity(rho):
    partial=validate(rho).reshape(2,2,2,2).transpose(0,3,2,1).reshape(4,4)
    return max(0.,float(-sum(v for v in np.linalg.eigvalsh(partial) if v<0)))

def canonical(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(row):
    return hashlib.sha256(canonical(row)).hexdigest()

def serialized(rho):
    return [[[round(float(v.real),12),round(float(v.imag),12)] for v in rr] for rr in validate(rho)]

class RecoveryLedger:
    def __init__(self,psi=None):
        self.psi=pure(bell() if psi is None else psi)
        self.rho=density(self.psi)
        self.environment=None
        self.coupling=None
        self.accumulated_phase=0.
        self.stage="MANDELBROT"
        self.receipts=[]
        self.tip="0"*64
        self.authorized_highwater=0
        self.append("PREPARE",{})
    def append(self,action,parameters):
        receipt={"protocol":PROTOCOL,"index":len(self.receipts),"previous":self.tip,
                 "stage":self.stage,"action":action,"parameters":parameters,
                 "density":serialized(self.rho),"purity":round(purity(self.rho),12)}
        self.tip=digest(receipt)
        self.receipts.append(receipt)
        return receipt
    def noise(self,p):
        if self.environment is not None:raise ValueError("environment already coupled")
        self.environment=joint_state(self.psi,p)
        self.coupling=strength(p)
        self.rho=reduced_system(self.environment)
        return self.append("DEPHASE",{"p":p})
    def local_attempt(self,theta):
        u=phase(theta)
        if self.environment is not None:
            self.environment=np.concatenate((u@self.environment[:4],u@self.environment[4:]))
            self.rho=reduced_system(self.environment)
            self.accumulated_phase+=theta
        else:
            self.rho=unitary(self.rho,u)
        return self.append("LOCAL_UNITARY",{"theta":theta})
    def joint_recovery(self):
        if self.environment is None:raise ValueError("environment inaccessible")
        inverse=phase(-self.accumulated_phase)
        joint=np.concatenate((inverse@self.environment[:4],inverse@self.environment[4:]))
        recovered=reverse_joint(joint,self.coupling)
        if not np.allclose(recovered[4:],0,atol=1e-10):
            raise ValueError("environment reset failed")
        self.rho=density(recovered[:4])
        self.environment=None
        self.accumulated_phase=0.
        return self.append("JOINT_RECOVERY",{"access":"system+environment"})
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        return self.append("TRAVERSE",{})
    def pin(self):
        return len(self.receipts),self.tip
    def verify(self,pin=None):
        previous="0"*64
        for i,receipt in enumerate(self.receipts):
            if receipt["protocol"]!=PROTOCOL or receipt["index"]!=i or receipt["previous"]!=previous:
                raise ValueError("chain inconsistent")
            previous=digest(receipt)
        if previous!=self.tip:raise ValueError("incorrect history tip")
        if pin is not None and self.pin()!=pin:return "HOLD_PIN_MISMATCH"
        return "MATCH_LOCAL_CHAIN"

class Qualification(unittest.TestCase):
    def test_01_bell_normalized(self):self.assertAlmostEqual(np.linalg.norm(bell()),1)
    def test_02_pure_density(self):self.assertAlmostEqual(purity(density(bell())),1)
    def test_03_noisy_purity(self):self.assertAlmostEqual(purity(dephase(density(bell()),.5)),.5)
    def test_04_noisy_negativity(self):self.assertAlmostEqual(negativity(dephase(density(bell()),.5)),0)
    def test_05_initial_negativity(self):self.assertAlmostEqual(negativity(density(bell())),.5)
    def test_06_dilation_unitary(self):self.assertTrue(np.allclose(dilation(.3).conj().T@dilation(.3),np.eye(8)))
    def test_07_reduced_matches_channel(self):
        for p in (0.,.13,.5,1.):
            self.assertTrue(np.allclose(reduced_system(joint_state(bell(),p)),dephase(density(bell()),p)))
    def test_08_joint_pure(self):self.assertAlmostEqual(np.vdot(joint_state(bell(),.5),joint_state(bell(),.5)).real,1)
    def test_09_joint_inversion(self):
        for p in (0.,.2,.5,1.):
            v=reverse_joint(joint_state(bell(),p),p)
            self.assertTrue(np.allclose(v[:4],bell()))
            self.assertTrue(np.allclose(v[4:],0))
    def test_10_local_unitary_preserves_purity(self):
        r=dephase(density(bell()),.5)
        self.assertAlmostEqual(purity(unitary(r,phase(.7))),.5)
    def test_11_local_unitary_cannot_purify(self):
        r=dephase(density(bell()),.5)
        for theta in (0.,1.,2.,3.):
            self.assertLess(purity(unitary(r,phase(theta))),.51)
    def test_12_known_phase_inverse(self):
        r=unitary(density(bell()),phase(.7))
        self.assertTrue(np.allclose(unitary(r,phase(-.7)),density(bell())))
    def test_13_fidelity_after_full_dephase(self):self.assertAlmostEqual(bell_fidelity(dephase(density(bell()),.5)),.5)
    def test_14_fidelity_after_joint_recovery(self):
        l=RecoveryLedger();l.noise(.5);l.joint_recovery()
        self.assertAlmostEqual(bell_fidelity(l.rho),1)
    def test_15_recovery_requires_environment(self):
        l=RecoveryLedger()
        with self.assertRaises(ValueError):l.joint_recovery()
    def test_16_invalid_probability(self):
        with self.assertRaises(ValueError):dilation(1.1)
    def test_17_invalid_nan(self):
        with self.assertRaises(ValueError):dilation(float("nan"))
    def test_18_invalid_state(self):
        with self.assertRaises(ValueError):pure([1,0])
    def test_19_invalid_unitary(self):
        with self.assertRaises(ValueError):unitary(density(bell()),np.zeros((4,4)))
    def test_20_repeat_coupling_refusal(self):
        l=RecoveryLedger();l.noise(.5)
        with self.assertRaises(ValueError):l.noise(.2)
    def test_21_sequence_retained(self):
        l=RecoveryLedger();l.noise(.5);l.local_attempt(.5);l.joint_recovery()
        self.assertEqual([x["action"] for x in l.receipts],["PREPARE","DEPHASE","LOCAL_UNITARY","JOINT_RECOVERY"])
        self.assertEqual(l.verify(),"MATCH_LOCAL_CHAIN")
    def test_22_history_not_custody(self):
        l=RecoveryLedger();l.noise(.5);l.joint_recovery()
        self.assertEqual(l.authorized_highwater,0)
    def test_23_jhook_cycle(self):
        l=RecoveryLedger()
        for _ in range(5):l.advance()
        self.assertEqual(l.stage,"MANDELBROT")
    def test_24_origin_retains_history(self):
        l=RecoveryLedger()
        for _ in range(4):l.advance()
        self.assertEqual(l.stage,"ORIGIN_0")
        self.assertEqual(len(l.receipts),5)
    def test_25_tamper(self):
        l=RecoveryLedger();l.noise(.3);l.receipts[1]["parameters"]["p"]=.7
        with self.assertRaises(ValueError):l.verify()
    def test_26_stale_pin(self):
        l=RecoveryLedger();pin=l.pin();l.advance()
        self.assertEqual(l.verify(pin),"HOLD_PIN_MISMATCH")
    def test_27_noisy_environment_not_automatically_reversed(self):
        l=RecoveryLedger();l.noise(.5);l.local_attempt(.9)
        self.assertAlmostEqual(purity(l.rho),.5)
        self.assertEqual(l.receipts[-1]["action"],"LOCAL_UNITARY")
    def test_28_environment_reset_state(self):
        l=RecoveryLedger();l.noise(.4);l.joint_recovery()
        self.assertIsNone(l.environment)
        self.assertAlmostEqual(purity(l.rho),1)
if __name__=="__main__":unittest.main()
