"""CONVERGENCE-041: deterministic fixture evaluation + signed review-only acceptance."""
import json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from controller040 import Controller,CYCLE
from evaluation041 import (Hold,canonical,sha,digest,evaluate,approval_statement,
                           verify_approval,Evaluations,GENESIS)

TIMES={"calendar":{"year":2026,"month":12,"day":11},
       "clock":{"hour":8,"minute":0,"second":0},
       "angle":{"degree":0,"arcminute":0,"arcsecond":0}}
MEMORY={k:k for k in CYCLE}
REFLECT={"receive":"incoming evidence","mirror":"counterexample","reflect":"comparison"}
GATES={"define_self":True,"fine_self":True,"others_not_self":True}
SUITE={"schema":"convergence.test-cases/041","cases":[
    {"name":"critical_a","input":"a","expected":1,"critical":True},
    {"name":"critical_b","input":"b","expected":2,"critical":True},
    {"name":"noncritical_c","input":"c","expected":3,"critical":False},
    {"name":"noncritical_d","input":"d","expected":4,"critical":False}]}
def lookup(**values):return {"schema":"convergence.lookup-function/041","outputs":values}

class Eval041Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name)
        self.base=root/"baseline.json";self.candidate=root/"candidate.json"
        self.suite=root/"tests.json";self.path=root/"results.sqlite"
        self.base.write_bytes(canonical(lookup(a=1,b=2,c=0,d=0)))
        self.candidate.write_bytes(canonical(lookup(a=1,b=2,c=3,d=4)))
        self.suite.write_bytes(canonical(SUITE))
        self.baseline_sha=sha(self.base.read_bytes())
        self.candidate_sha=sha(self.candidate.read_bytes())
        self.tests_sha=sha(self.suite.read_bytes())
        self.controller=Controller(self.baseline_sha)
        self.controller.observe("self_agent","external_one","a"*64,{"kind":"test"})
        self.controller.observe("self_agent","external_two","b"*64,{"kind":"review"})
        self.submit()
        self.private=Ed25519PrivateKey.generate()
        self.public=self.private.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pub_sha=sha(bytes.fromhex(self.public))
        self.nonce="operator_review_041"
    def rebuild_plan(self):
        self.controller=Controller(self.baseline_sha)
        self.controller.observe("self_agent","external_one","a"*64,{"kind":"test"})
        self.controller.observe("self_agent","external_two","b"*64,{"kind":"review"})
        self.submit()
    def submit(self):
        self.controller.propose("plan_041_test",self.baseline_sha,
            {"description":"pure lookup candidate","candidate_sha":self.candidate_sha},
            [1,2],TIMES,MEMORY,REFLECT)
        self.controller.evaluate("plan_041_test",GATES,self.baseline_sha)
    def eval(self,threshold=1):
        return evaluate(self.controller,"plan_041_test",
                        self.base,self.candidate,self.suite,self.tests_sha,threshold)
    def signed(self,evidence):
        statement=approval_statement(evidence,self.nonce)
        return self.private.sign(canonical(statement)).hex()
    def test_001_exact_candidate_gain(self):
        report=self.eval()
        self.assertTrue(report["qualified"])
        self.assertEqual(report["noncritical_gain"],2)
    def test_002_execution_never_permitted(self):
        report=self.eval()
        self.assertEqual(report["execution"],"NOT_EXECUTED")
        self.assertFalse(report["baseline_modified"])
        self.assertFalse(self.controller.status()["self_modified"])
    def test_003_critical_regression_rejected(self):
        self.candidate.write_bytes(canonical(lookup(a=0,b=2,c=3,d=4)))
        self.candidate_sha=sha(self.candidate.read_bytes());self.rebuild_plan()
        report=self.eval()
        self.assertFalse(report["qualified"])
        self.assertEqual(report["critical_regression"],["critical_a"])
    def test_004_candidate_missing_critical_rejected(self):
        self.candidate.write_bytes(canonical(lookup(a=1,c=3,d=4)))
        self.candidate_sha=sha(self.candidate.read_bytes());self.rebuild_plan()
        report=self.eval()
        self.assertFalse(report["qualified"])
        self.assertEqual(report["critical_failures"],["critical_b"])
    def test_005_zero_gain_below_threshold_rejected(self):
        self.candidate.write_bytes(canonical(lookup(a=1,b=2,c=0,d=0,unused=5)))
        self.candidate_sha=sha(self.candidate.read_bytes());self.rebuild_plan()
        report=self.eval()
        self.assertFalse(report["qualified"])
        self.assertEqual(report["noncritical_gain"],0)
    def test_006_pinned_baseline_mutation_rejected(self):
        self.base.write_bytes(self.base.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"fixture bytes differ"):
            self.eval()
    def test_007_pinned_candidate_mutation_rejected(self):
        self.candidate.write_bytes(self.candidate.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"fixture bytes differ"):
            self.eval()
    def test_008_pinned_tests_mutation_rejected(self):
        self.suite.write_bytes(self.suite.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"fixture bytes differ"):
            self.eval()
    def test_009_duplicate_test_identifier_rejected(self):
        changed=json.loads(self.suite.read_bytes())
        changed["cases"][1]["name"]="critical_a"
        self.suite.write_bytes(canonical(changed))
        self.tests_sha=sha(self.suite.read_bytes())
        with self.assertRaisesRegex(Hold,"duplicate test"):
            self.eval()
    def test_010_no_critical_case_rejected(self):
        changed=json.loads(self.suite.read_bytes())
        for c in changed["cases"]:c["critical"]=False
        self.suite.write_bytes(canonical(changed))
        self.tests_sha=sha(self.suite.read_bytes())
        with self.assertRaisesRegex(Hold,"at least one critical"):
            self.eval()
    def test_011_no_live_code_execution(self):
        report=self.eval()
        self.assertEqual(report["baseline_sha"],self.baseline_sha)
        self.assertTrue(self.candidate.exists())
    def test_012_exact_evidence_retention(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            result=e.retain(report,GENESIS)
            self.assertEqual(e.audit(result["tip"])["count"],1)
    def test_013_failing_evaluation_also_retained(self):
        self.candidate.write_bytes(canonical(lookup(a=0,b=2,c=3,d=4)))
        self.candidate_sha=sha(self.candidate.read_bytes());self.rebuild_plan()
        report=self.eval()
        with Evaluations(self.path) as e:
            result=e.retain(report,GENESIS)
            self.assertFalse(result["qualified"])
    def test_014_replayed_evaluation_denied(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            result=e.retain(report,GENESIS)
            with self.assertRaises(Exception):
                e.retain(report,result["tip"])
    def test_015_evaluation_rollback_rejected(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            result=e.retain(report,GENESIS)
            e.db.execute("DELETE FROM evaluations")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                e.audit(result["tip"])
    def test_016_evidence_modification_detected(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            result=e.retain(report,GENESIS)
            e.db.execute("UPDATE evaluations SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"commitment corrupted"):
                e.audit(result["tip"])
    def test_017_unsigned_approval_refused(self):
        report=self.eval()
        with self.assertRaisesRegex(Hold,"signature invalid"):
            verify_approval(report,self.nonce,self.public,"0"*128,self.pub_sha)
    def test_018_wrong_approver_identity_denied(self):
        report=self.eval()
        with self.assertRaisesRegex(Hold,"enrollment pin mismatch"):
            verify_approval(report,self.nonce,self.public,self.signed(report),"a"*64)
    def test_019_approval_only_after_retention(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            with self.assertRaisesRegex(Hold,"not retained"):
                e.approve(report,self.nonce,self.public,self.signed(report),self.pub_sha)
    def test_020_rejected_candidate_cannot_be_approved(self):
        self.candidate.write_bytes(canonical(lookup(a=0,b=2,c=3,d=4)))
        self.candidate_sha=sha(self.candidate.read_bytes());self.rebuild_plan()
        report=self.eval()
        with self.assertRaisesRegex(Hold,"rejected candidate"):
            approval_statement(report,self.nonce)
    def test_021_exact_signed_review_only_approval(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            e.retain(report,GENESIS)
            result=e.approve(report,self.nonce,self.public,self.signed(report),self.pub_sha)
            self.assertEqual(result["execution"],"NOT_EXECUTED")
            self.assertEqual(result["deployment"],"HOLD")
    def test_022_double_approval_nonce_denied(self):
        report=self.eval()
        with Evaluations(self.path) as e:
            e.retain(report,GENESIS)
            e.approve(report,self.nonce,self.public,self.signed(report),self.pub_sha)
            with self.assertRaises(Exception):
                e.approve(report,self.nonce,self.public,self.signed(report),self.pub_sha)
    def test_023_approval_substituted_evidence_denied(self):
        report=self.eval()
        sig=self.signed(report)
        altered=dict(report);altered["noncritical_gain"]=99
        with self.assertRaisesRegex(Hold,"digest mismatch"):
            verify_approval(altered,self.nonce,self.public,sig,self.pub_sha)
    def test_024_wrong_expected_baseline_rejected(self):
        self.controller.baseline_sha="f"*64
        with self.assertRaisesRegex(Hold,"original baseline drift"):
            self.eval()
    def test_025_noncanonical_tests_rejected(self):
        self.suite.write_text(json.dumps(SUITE,indent=2))
        self.tests_sha=sha(self.suite.read_bytes())
        with self.assertRaisesRegex(Hold,"noncanonical fixture"):
            self.eval()
    def test_026_finite_case_ceiling(self):
        x=json.loads(self.suite.read_bytes())
        x["cases"]=[{"name":"case_"+str(i).zfill(5),"input":"a","expected":1,"critical":True}
                    for i in range(65)]
        self.suite.write_bytes(canonical(x));self.tests_sha=sha(self.suite.read_bytes())
        with self.assertRaisesRegex(Hold,"outside bound"):
            self.eval()
if __name__=="__main__":unittest.main(verbosity=2)
