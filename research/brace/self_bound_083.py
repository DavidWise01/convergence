"""SELF-BOUND-083 — Three-qubit repetition code and temporal custody boundary.

Classical exact statevector simulator (8 complex amplitudes), not hardware.
The code corrects one X error, not arbitrary Pauli errors or two X errors.
"""
import hashlib, json, math, unittest
import numpy as np

PROTOCOL="SELF-BOUND-083/QEC-REPETITION-1"
PATH=("MANDELBROT","JULIA","ER_TUNNEL","J_HOOK","ORIGIN_0","MANDELBROT")
I=np.eye(2,dtype=complex)
X=np.array([[0,1],[1,0]],dtype=complex)
Z=np.diag([1,-1]).astype(complex)

def kron(*factors):
    value=np.array([[1.]],dtype=complex)
    for f in factors: value=np.kron(value,f)
    return value
XOPS=tuple(kron(*(X if j==i else I for j in range(3))) for i in range(3))
S1=kron(Z,Z,I)
S2=kron(I,Z,Z)
STABILIZERS=(S1,S2)
PROJECTORS={(s,t):(np.eye(8,dtype=complex)+s*S1)@(np.eye(8,dtype=complex)+t*S2)/4
            for s in (-1,1) for t in (-1,1)}
ERROR_LOCATION={(1,1):None,(-1,1):0,(-1,-1):1,(1,-1):2}

def normalized(v):
    a=np.asarray(v,dtype=complex)
    if a.shape!=(8,) or not np.all(np.isfinite(a)):raise ValueError("invalid three-qubit vector")
    n=np.linalg.norm(a)
    if n==0:raise ValueError("zero quantum vector")
    return a/n

def logical(alpha,beta):
    a,b=complex(alpha),complex(beta)
    if not all(math.isfinite(z.real) and math.isfinite(z.imag) for z in (a,b)):raise ValueError("invalid logical amplitudes")
    n=math.sqrt(abs(a)**2+abs(b)**2)
    if n==0:raise ValueError("zero logical state")
    out=np.zeros(8,complex)
    out[0]=a/n
    out[7]=b/n
    return out

def apply_x(state,qubit):
    if type(qubit) is not int or qubit not in (0,1,2):raise ValueError("invalid qubit")
    return XOPS[qubit]@normalized(state)

def syndrome_distribution(state):
    v=normalized(state)
    return {key:float(np.real(np.vdot(v,P@v))) for key,P in PROJECTORS.items()}

def measure_syndrome(state):
    """Only accept certain syndrome for deterministic error qualification."""
    v=normalized(state)
    probabilities=syndrome_distribution(v)
    outcomes=[k for k,p in probabilities.items() if abs(p-1)<1e-10]
    if len(outcomes)!=1:raise ValueError("syndrome measurement requires sampling")
    syndrome=outcomes[0]
    projected=PROJECTORS[syndrome]@v
    return syndrome,normalized(projected)

def recover(state):
    syndrome,post=measure_syndrome(state)
    location=ERROR_LOCATION[syndrome]
    corrected=post if location is None else apply_x(post,location)
    return corrected,syndrome,location

def fidelity(a,b):
    return float(abs(np.vdot(normalized(a),normalized(b)))**2)

def code_probability(state):
    return syndrome_distribution(state)[(1,1)]

def encoded_density(state):
    v=normalized(state)
    return np.outer(v,v.conj())

def digest(record):
    return hashlib.sha256(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def amplitudes(state):
    return [[round(float(z.real),12),round(float(z.imag),12)] for z in normalized(state)]

class CorrectionLedger:
    def __init__(self,initial):
        self.original=normalized(initial)
        self.state=self.original.copy()
        self.stage="MANDELBROT"
        self.tip="0"*64
        self.history=[]
        self.authorized_highwater=0
        self.append("ENCODE",{})
    def append(self,action,parameters):
        receipt={"protocol":PROTOCOL,"seq":len(self.history),"previous":self.tip,
                 "stage":self.stage,"action":action,"parameters":parameters,
                 "state":amplitudes(self.state)}
        self.tip=digest(receipt)
        self.history.append(receipt)
        return receipt
    def error(self,qubit):
        self.state=apply_x(self.state,qubit)
        return self.append("BIT_FLIP",{"qubit":qubit})
    def correct(self):
        self.state,syndrome,location=recover(self.state)
        self.append("SYNDROME_AND_RECOVERY",{"syndrome":list(syndrome),"location":location})
        return syndrome,location
    def advance(self):
        self.stage=PATH[PATH.index(self.stage)+1]
        return self.append("TRAVERSE",{})
    def pin(self):return (len(self.history),self.tip)
    def verify(self,pin=None):
        previous="0"*64
        for i,record in enumerate(self.history):
            if record["protocol"]!=PROTOCOL or record["seq"]!=i or record["previous"]!=previous:
                raise ValueError("invalid retained predecessor")
            previous=digest(record)
        if previous!=self.tip:raise ValueError("history tip mismatch")
        if pin is not None and pin!=self.pin():return "HOLD_PIN_MISMATCH"
        return "MATCH_LOCAL_CHAIN"

class Qualification(unittest.TestCase):
    def setUp(self):
        self.psi=logical(1,1j)
    def test_01_encoded_normalization(self):self.assertAlmostEqual(np.linalg.norm(self.psi),1)
    def test_02_zero_logical(self):
        with self.assertRaises(ValueError):logical(0,0)
    def test_03_bad_logical(self):
        with self.assertRaises(ValueError):logical(float("nan"),0)
    def test_04_wrong_vector(self):
        with self.assertRaises(ValueError):normalized([1,0])
    def test_05_codewords(self):
        self.assertAlmostEqual(abs(logical(1,0)[0]),1)
        self.assertAlmostEqual(abs(logical(0,1)[7]),1)
    def test_06_stabilizer_codeword(self):
        for s in STABILIZERS:self.assertTrue(np.allclose(s@self.psi,self.psi))
    def test_07_error_location_zero(self):self.assertEqual(measure_syndrome(apply_x(self.psi,0))[0],(-1,1))
    def test_08_error_location_one(self):self.assertEqual(measure_syndrome(apply_x(self.psi,1))[0],(-1,-1))
    def test_09_error_location_two(self):self.assertEqual(measure_syndrome(apply_x(self.psi,2))[0],(1,-1))
    def test_10_no_error(self):self.assertEqual(measure_syndrome(self.psi)[0],(1,1))
    def test_11_zero_corrected(self):self.assertAlmostEqual(fidelity(self.psi,recover(apply_x(self.psi,0))[0]),1)
    def test_12_one_corrected(self):self.assertAlmostEqual(fidelity(self.psi,recover(apply_x(self.psi,1))[0]),1)
    def test_13_two_corrected(self):self.assertAlmostEqual(fidelity(self.psi,recover(apply_x(self.psi,2))[0]),1)
    def test_14_no_error_corrected(self):self.assertAlmostEqual(fidelity(self.psi,recover(self.psi)[0]),1)
    def test_15_double_flip_limitation(self):
        double=apply_x(apply_x(self.psi,0),1)
        corrected,_,_=recover(double)
        self.assertLess(fidelity(self.psi,corrected),.5)
    def test_16_phase_error_limitation(self):
        err=kron(Z,I,I)@self.psi
        self.assertEqual(measure_syndrome(err)[0],(1,1))
        self.assertLess(fidelity(self.psi,err),.5)
    def test_17_invalid_qubit(self):
        with self.assertRaises(ValueError):apply_x(self.psi,3)
    def test_18_syndrome_sum(self):self.assertAlmostEqual(sum(syndrome_distribution(self.psi).values()),1)
    def test_19_projector_orthogonal(self):
        for a,Pa in PROJECTORS.items():
            for b,Pb in PROJECTORS.items():
                if a!=b:self.assertTrue(np.allclose(Pa@Pb,0))
    def test_20_projectors_sum_identity(self):self.assertTrue(np.allclose(sum(PROJECTORS.values()),np.eye(8)))
    def test_21_code_probability(self):self.assertAlmostEqual(code_probability(self.psi),1)
    def test_22_bad_deterministic_syndrome(self):
        mixture=normalized(self.psi+apply_x(self.psi,0))
        with self.assertRaises(ValueError):measure_syndrome(mixture)
    def test_23_density_trace(self):self.assertAlmostEqual(np.trace(encoded_density(self.psi)).real,1)
    def test_24_density_purity(self):
        r=encoded_density(self.psi)
        self.assertAlmostEqual(np.trace(r@r).real,1)
    def test_25_ledger_recovery(self):
        ledger=CorrectionLedger(self.psi);ledger.error(1)
        self.assertEqual(ledger.correct(),((-1,-1),1))
        self.assertAlmostEqual(fidelity(ledger.state,self.psi),1)
    def test_26_ledger_preserves_error_event(self):
        ledger=CorrectionLedger(self.psi);ledger.error(0);ledger.correct()
        self.assertEqual([x["action"] for x in ledger.history],["ENCODE","BIT_FLIP","SYNDROME_AND_RECOVERY"])
    def test_27_jhook_return(self):
        ledger=CorrectionLedger(self.psi)
        for _ in range(5):ledger.advance()
        self.assertEqual(ledger.stage,"MANDELBROT")
    def test_28_origin_retains_history(self):
        ledger=CorrectionLedger(self.psi)
        for _ in range(4):ledger.advance()
        self.assertEqual((ledger.stage,len(ledger.history)),("ORIGIN_0",5))
    def test_29_no_custody_promotion(self):
        ledger=CorrectionLedger(self.psi);ledger.error(0);ledger.correct()
        self.assertEqual(ledger.authorized_highwater,0)
    def test_30_chain_tamper(self):
        ledger=CorrectionLedger(self.psi);ledger.error(1)
        ledger.history[1]["parameters"]["qubit"]=2
        with self.assertRaises(ValueError):ledger.verify()
    def test_31_stale_external_pin(self):
        ledger=CorrectionLedger(self.psi);pin=ledger.pin();ledger.error(0)
        self.assertEqual(ledger.verify(pin),"HOLD_PIN_MISMATCH")
    def test_32_local_verify(self):
        ledger=CorrectionLedger(self.psi);ledger.error(2);ledger.correct()
        self.assertEqual(ledger.verify(),"MATCH_LOCAL_CHAIN")
if __name__=="__main__":unittest.main()
