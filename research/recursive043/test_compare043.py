"""CONVERGENCE-043 synthetic cross-version manifest adversarial suite.

The positive unit control uses two *declared* Python versions; the GitHub
Actions matrix is the actual Python 3.12 vs 3.13 reproduction evidence.
"""
import json,shutil,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from runner043 import produce
from compare043 import compare,canonical,digest,hashbytes,Hold,Archive,GENESIS,review_statement,verify_review

class Environments043Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.a=self.root/"python_312";self.b=self.root/"python_313"
        produce("python_312",self.a)
        shutil.copytree(self.a,self.b)
        manifest=json.loads((self.b/"manifest.json").read_bytes())
        manifest["environment"]="python_313"
        manifest["python_version"]="3.13.0" if manifest["python_version"].startswith("3.12") else "3.12.0"
        (self.b/"manifest.json").write_bytes(canonical(manifest))
        self.archive=self.root/"comparison.sqlite"
        self.key=Ed25519PrivateKey.generate()
        self.public=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pubpin=hashbytes(bytes.fromhex(self.public))
        self.nonce="review_043_challenge_0001"
    def test_001_exact_reports_match(self):
        self.assertTrue(compare(self.a,self.b)["same_evidence"])
    def test_002_matching_candidate_qualifies_only_for_review(self):
        c=compare(self.a,self.b)
        self.assertTrue(c["qualified"]);self.assertEqual(c["deployment"],"HOLD")
    def test_003_different_python_environment_required(self):
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["python_version"]=json.loads((self.a/"manifest.json").read_bytes())["python_version"]
        (self.b/"manifest.json").write_bytes(canonical(m))
        with self.assertRaisesRegex(Hold,"distinct Python environments"):
            compare(self.a,self.b)
    def test_004_different_environment_name_required(self):
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["environment"]="python_312"
        (self.b/"manifest.json").write_bytes(canonical(m))
        with self.assertRaisesRegex(Hold,"distinct Python environments"):
            compare(self.a,self.b)
    def test_005_modified_evaluation_without_new_sha_rejected(self):
        p=self.b/"evaluation.json"
        p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"noncanonical"):
            compare(self.a,self.b)
    def test_006_modified_manifest_digest_rejected(self):
        p=self.b/"manifest.json";m=json.loads(p.read_bytes())
        m["evaluation_sha256"]="f"*64;p.write_bytes(canonical(m))
        with self.assertRaisesRegex(Hold,"report byte digest mismatch"):
            compare(self.a,self.b)
    def test_007_inner_evidence_forgery_denied(self):
        p=self.b/"evaluation.json";r=json.loads(p.read_bytes())
        r["noncritical_gain"]=99
        p.write_bytes(canonical(r))
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["evaluation_sha256"]=hashbytes(p.read_bytes())
        (self.b/"manifest.json").write_bytes(canonical(m))
        with self.assertRaisesRegex(Hold,"inner commitment mismatch"):
            compare(self.a,self.b)
    def test_008_validly_rehashed_competing_report_rejected(self):
        p=self.b/"evaluation.json";r=json.loads(p.read_bytes())
        r["noncritical_gain"]=0;r["evidence_sha"]=digest({k:v for k,v in r.items() if k!="evidence_sha"})
        p.write_bytes(canonical(r))
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["evaluation_sha256"]=hashbytes(p.read_bytes())
        m["evaluation_digest"]=r["evidence_sha"]
        (self.b/"manifest.json").write_bytes(canonical(m))
        outcome=compare(self.a,self.b)
        self.assertFalse(outcome["qualified"])
        self.assertEqual(outcome["rejection_reason"],"CROSS_ENVIRONMENT_DIVERGENCE")
    def test_009_rejection_receipt_retained(self):
        p=self.b/"evaluation.json";r=json.loads(p.read_bytes())
        r["noncritical_gain"]=0;r["evidence_sha"]=digest({k:v for k,v in r.items() if k!="evidence_sha"})
        p.write_bytes(canonical(r));m=json.loads((self.b/"manifest.json").read_bytes())
        m["evaluation_sha256"]=hashbytes(p.read_bytes());m["evaluation_digest"]=r["evidence_sha"]
        (self.b/"manifest.json").write_bytes(canonical(m))
        outcome=compare(self.a,self.b)
        with Archive(self.archive) as a:
            receipt=a.retain("nonce_043_000001",outcome,GENESIS)
            self.assertFalse(receipt["qualified"])
            self.assertEqual(a.audit(receipt["tip"])["count"],1)
    def test_010_missing_environment_manifest_denied(self):
        (self.b/"manifest.json").unlink()
        with self.assertRaisesRegex(Hold,"missing"):
            compare(self.a,self.b)
    def test_011_missing_evaluation_denied(self):
        (self.b/"evaluation.json").unlink()
        with self.assertRaisesRegex(Hold,"missing"):
            compare(self.a,self.b)
    def test_012_symlinked_evidence_denied(self):
        p=self.b/"evaluation.json";p.unlink();p.symlink_to(self.a/"evaluation.json")
        with self.assertRaisesRegex(Hold,"linked"):
            compare(self.a,self.b)
    def test_013_compared_report_retained(self):
        outcome=compare(self.a,self.b)
        with Archive(self.archive) as a:
            receipt=a.retain("nonce_043_000001",outcome,GENESIS)
            self.assertTrue(receipt["qualified"])
    def test_014_repeated_nonce_denied(self):
        outcome=compare(self.a,self.b)
        with Archive(self.archive) as a:
            first=a.retain("nonce_043_000001",outcome,GENESIS)
            with self.assertRaisesRegex(Hold,"consumed comparison nonce"):
                a.retain("nonce_043_000001",outcome,first["tip"])
    def test_015_rollback_against_tip_denied(self):
        outcome=compare(self.a,self.b)
        with Archive(self.archive) as a:
            first=a.retain("nonce_043_000001",outcome,GENESIS)
            a.db.execute("DELETE FROM comparisons")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                a.audit(first["tip"])
    def test_016_mutated_receipt_denied(self):
        outcome=compare(self.a,self.b)
        with Archive(self.archive) as a:
            first=a.retain("nonce_043_000001",outcome,GENESIS)
            a.db.execute("UPDATE comparisons SET commitment=? WHERE ordinal=1",("a"*64,))
            with self.assertRaisesRegex(Hold,"retained comparison corrupted"):
                a.audit(first["tip"])
    def test_017_reviewer_signature_verified(self):
        comparison=compare(self.a,self.b)
        statement=review_statement(comparison,self.nonce)
        sig=self.key.sign(canonical(statement)).hex()
        result=verify_review(comparison,self.nonce,self.public,self.pubpin,sig)
        self.assertEqual(result["status"],"SIGNED_REVIEW_ONLY")
        self.assertEqual(result["deployment"],"HOLD")
    def test_018_wrong_reviewer_identity_denied(self):
        c=compare(self.a,self.b)
        statement=review_statement(c,self.nonce)
        sig=self.key.sign(canonical(statement)).hex()
        with self.assertRaisesRegex(Hold,"reviewer enrollment mismatch"):
            verify_review(c,self.nonce,self.public,"f"*64,sig)
    def test_019_forged_signature_denied(self):
        c=compare(self.a,self.b)
        with self.assertRaisesRegex(Hold,"reviewer signature invalid"):
            verify_review(c,self.nonce,self.public,self.pubpin,"0"*128)
    def test_020_divergence_cannot_be_review_approved(self):
        c=compare(self.a,self.b)
        c["same_evidence"]=False;c["qualified"]=False
        c["comparison_sha"]=digest({k:v for k,v in c.items() if k!="comparison_sha"})
        with self.assertRaisesRegex(Hold,"divergent or rejected"):
            review_statement(c,self.nonce)
    def test_021_changed_review_statement_denied(self):
        c=compare(self.a,self.b)
        statement=review_statement(c,self.nonce)
        sig=self.key.sign(canonical(statement)).hex()
        with self.assertRaisesRegex(Hold,"reviewer signature invalid"):
            verify_review(c,"review_043_challenge_0002",self.public,self.pubpin,sig)
    def test_022_fabricated_comparison_digest_denied(self):
        c=compare(self.a,self.b);c["comparison_sha"]="f"*64
        with self.assertRaisesRegex(Hold,"comparison modified"):
            review_statement(c,self.nonce)
    def test_023_attempted_execution_report_denied(self):
        p=self.b/"evaluation.json";r=json.loads(p.read_bytes())
        r["execution"]="EXECUTED";r["evidence_sha"]=digest({k:v for k,v in r.items() if k!="evidence_sha"})
        p.write_bytes(canonical(r));m=json.loads((self.b/"manifest.json").read_bytes())
        m["evaluation_sha256"]=hashbytes(p.read_bytes());m["evaluation_digest"]=r["evidence_sha"]
        (self.b/"manifest.json").write_bytes(canonical(m))
        with self.assertRaisesRegex(Hold,"attempted execution"):
            compare(self.a,self.b)
    def test_024_noncanonical_manifest_denied(self):
        p=self.b/"manifest.json";p.write_text(json.dumps(json.loads(p.read_bytes()),indent=2))
        with self.assertRaisesRegex(Hold,"noncanonical"):
            compare(self.a,self.b)
if __name__=="__main__":unittest.main(verbosity=2)
