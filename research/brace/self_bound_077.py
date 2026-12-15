"""SELF-BOUND-077 — Coupled sphere quantum-state qualification.

A mathematically exact two-qubit complex state simulator, not a physical
quantum device, a quantum-gravity theory, or a wormhole simulation.
"""
import cmath
import hashlib
import json
import math
import unittest

PROTOCOL = "SELF-BOUND-077/TWO-SPHERE-QSTATE-1"
PATH = ("MANDELBROT", "JULIA", "ER_TUNNEL", "J_HOOK", "ORIGIN_0", "MANDELBROT")

def complex_pair(z):
    return [float(z.real), float(z.imag)]

def finite_complex(z):
    if not isinstance(z, complex):
        z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError("nonfinite amplitude")
    return z

def normalized(values):
    if len(values) != 4:
        raise ValueError("joint state must have four amplitudes")
    z = [finite_complex(a) for a in values]
    size = math.sqrt(sum(abs(a)**2 for a in z))
    if size <= 0:
        raise ValueError("zero quantum state")
    return tuple(a/size for a in z)

def tensor(a, b):
    if len(a)!=2 or len(b)!=2:
        raise ValueError("two two-level subsystems required")
    return normalized([x*y for x in a for y in b])

def bell():
    return normalized([1, 0, 0, 1])

def overlap(a, b):
    return sum(x.conjugate()*y for x, y in zip(a,b))

def concurrence(psi):
    a,b,c,d = normalized(psi)
    return min(1.0, 2*abs(a*d-b*c))

def reduced_density_A(psi):
    a,b,c,d = normalized(psi)
    return ((abs(a)**2+abs(b)**2, a*c.conjugate()+b*d.conjugate()),
            (c*a.conjugate()+d*b.conjugate(), abs(c)**2+abs(d)**2))

def purity_A(psi):
    rho = reduced_density_A(psi)
    return sum(abs(rho[i][j])**2 for i in range(2) for j in range(2))

def probabilities(psi):
    return tuple(abs(a)**2 for a in normalized(psi))

def phase_on_B(psi, theta):
    if not isinstance(theta,(float,int)) or isinstance(theta,bool) or not math.isfinite(theta):
        raise ValueError("invalid phase")
    u = cmath.exp(1j*theta)
    return normalized([a*(u if i%2 else 1) for i,a in enumerate(psi)])

def controlled_not(psi):
    a,b,c,d = normalized(psi)
    return (a,b,d,c)

def x_hadamard():
    inv=1/math.sqrt(2)
    return (inv,inv)

def generate_bell():
    return controlled_not(tensor(x_hadamard(),(1,0)))

def classical_radius(x,y,z):
    v=[x,y,z]
    if any(type(t) not in (int,float) or not math.isfinite(t) for t in v):
        raise ValueError("invalid spatial coordinate")
    return math.sqrt(sum(t*t for t in v))

def classical_phase(radius, gravity_coefficient, expansion_coefficient, dt):
    v=(radius,gravity_coefficient,expansion_coefficient,dt)
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
        raise ValueError("invalid classical parameters")
    if radius<0 or dt<0:raise ValueError("negative radius or duration")
    return (expansion_coefficient*radius-gravity_coefficient/(1+radius))*dt

class JointLedger:
    def __init__(self,initial):
        self.psi=normalized(initial)
        self.stage="MANDELBROT"
        self.history=[]
        self.tip="0"*64
        self.origin_visits=0
        self.authorized_highwater=0
        self.record("INITIAL", 0)
    def record(self,action,t):
        if type(t) is not int or t<0:raise ValueError("invalid logical clock")
        receipt={"protocol":PROTOCOL,"index":len(self.history),
                 "previous":self.tip,"stage":self.stage,"action":action,
                 "time":t,"amplitudes":[complex_pair(a) for a in self.psi],
                 "concurrence":round(concurrence(self.psi),12)}
        packed=json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        self.tip=hashlib.sha256(packed).hexdigest()
        self.history.append(receipt)
        return receipt
    def advance(self,t,phase=0.0):
        expected=PATH[PATH.index(self.stage)+1]
        self.psi=phase_on_B(self.psi,phase)
        self.stage=expected
        if expected=="ORIGIN_0":self.origin_visits+=1
        return self.record("PASSAGE",t)
    def verify(self):
        prior="0"*64
        for index,receipt in enumerate(self.history):
            if receipt["index"]!=index or receipt["previous"]!=prior or receipt["protocol"]!=PROTOCOL:
                raise ValueError("historical chain broken")
            packed=json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
            prior=hashlib.sha256(packed).hexdigest()
        if prior!=self.tip:raise ValueError("tip mismatch")
        return True

class Qualification(unittest.TestCase):
    def test_01_normalization(self):
        self.assertAlmostEqual(sum(probabilities(bell())),1.0)
    def test_02_zero_refused(self):
        with self.assertRaises(ValueError): normalized([0,0,0,0])
    def test_03_wrong_dimension(self):
        with self.assertRaises(ValueError): normalized([1,0])
    def test_04_nonfinite(self):
        with self.assertRaises(ValueError): normalized([1,0,complex(float("nan")),0])
    def test_05_product_separable(self):
        self.assertAlmostEqual(concurrence(tensor((1,0),(0,1))),0)
    def test_06_bell_entangled(self):
        self.assertAlmostEqual(concurrence(bell()),1)
    def test_07_bell_preparation(self):
        self.assertAlmostEqual(abs(overlap(generate_bell(),bell()))**2,1)
    def test_08_bell_probability(self):
        self.assertEqual(tuple(round(x,8) for x in probabilities(bell())),(.5,0,0,.5))
    def test_09_bell_reduced_purity(self):
        self.assertAlmostEqual(purity_A(bell()),.5)
    def test_10_product_reduced_purity(self):
        self.assertAlmostEqual(purity_A(tensor((1,0),(0,1))),1)
    def test_11_phase_unitary_norm(self):
        self.assertAlmostEqual(sum(probabilities(phase_on_B(bell(),.71))),1)
    def test_12_phase_preserves_entanglement(self):
        self.assertAlmostEqual(concurrence(phase_on_B(bell(),1.2)),1)
    def test_13_phase_no_entanglement_creation(self):
        self.assertAlmostEqual(concurrence(phase_on_B(tensor((1,0),(1,0)),.6)),0)
    def test_14_gravity_expansion_phase(self):
        self.assertTrue(math.isfinite(classical_phase(17.147,0.2,0.01,1)))
    def test_15_coordinate_endpoint(self):
        self.assertAlmostEqual(classical_radius(9.9,9.9,9.9),9.9*math.sqrt(3))
    def test_16_origin(self):
        self.assertEqual(classical_radius(0,0,0),0)
    def test_17_full_jhook_loop(self):
        j=JointLedger(bell())
        for t in range(1,6):j.advance(t)
        self.assertEqual(j.stage,"MANDELBROT")
        self.assertEqual(j.origin_visits,1)
    def test_18_append_only_history(self):
        j=JointLedger(bell())
        for t in range(1,11):j.advance(t)
        self.assertEqual(len(j.history),11)
        self.assertEqual(j.origin_visits,2)
        self.assertTrue(j.verify())
    def test_19_no_custody_promotion(self):
        j=JointLedger(bell())
        for t in range(1,51):j.advance(t,.01)
        self.assertEqual(j.authorized_highwater,0)
    def test_20_tampered_receipt_rejected(self):
        j=JointLedger(bell())
        j.advance(1)
        j.history[0]["time"]=999
        with self.assertRaises(ValueError):j.verify()
    def test_21_phase_nonfinite_refused(self):
        with self.assertRaises(ValueError):phase_on_B(bell(),float("inf"))
    def test_22_entanglement_not_classical(self):
        p=tensor((1,0),(1,0))
        self.assertAlmostEqual(concurrence(p),0)
        self.assertAlmostEqual(concurrence(bell()),1)
    def test_23_history_state_unchanged_at_zero(self):
        j=JointLedger(bell())
        for t in range(1,5):j.advance(t)
        self.assertEqual(j.stage,"ORIGIN_0")
        self.assertAlmostEqual(concurrence(j.psi),1)
        self.assertEqual(len(j.history),5)
    def test_24_invalid_gravity_input(self):
        with self.assertRaises(ValueError):classical_phase(-1,.1,.01,1)
if __name__=="__main__":unittest.main()
