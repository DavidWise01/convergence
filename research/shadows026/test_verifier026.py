"""CONVERGENCE-026 fixture tests. Synthetic examples are NOT HJC-125 matrices."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from verifier026 import qualify,QualificationHold,rank

def synthetic(n,discard):
    return [["0" if i==j==discard else "1" if i==j else "0" for j in range(n)] for i in range(n)]

class OriginalSource026Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"bundle.json"
        self.source={"repository":"example/synthetic-fixtures-only",
            "artifact":"synthetic-test-not-original","commit":"fixture",
            "original_artifact_sha256":"fixture-not-authenticated"}
    def bundle(self,m):
        self.path.write_text(json.dumps({"schema":"convergence.original-projections/1",
            "source":self.source,"projections":m}))
        return hashlib.sha256(self.path.read_bytes()).hexdigest()
    def test_001_unavailable_original_fails_closed(self):
        with self.assertRaisesRegex(QualificationHold,"unavailable"):
            qualify(self.path,"0"*64)
    def test_002_unpinned_source_rejected(self):
        d=self.bundle([synthetic(4,3),synthetic(4,2)])
        with self.assertRaisesRegex(QualificationHold,"pin required"):
            qualify(self.path,"",required_count=2,dimension=4,individual_rank=3)
    def test_003_wrong_digest_rejected(self):
        self.bundle([synthetic(4,3),synthetic(4,2)])
        with self.assertRaisesRegex(QualificationHold,"SHA-256 mismatch"):
            qualify(self.path,"f"*64,required_count=2,dimension=4,individual_rank=3)
    def test_004_synthetic_complementary_joint_rank(self):
        pin=self.bundle([synthetic(4,3),synthetic(4,2)])
        r=qualify(self.path,pin,required_count=2,dimension=4,individual_rank=3)
        self.assertEqual((r["joint_rank"],r["common_kernel_dimension"]),(4,0))
    def test_005_synthetic_repeated_kernel_not_unique(self):
        pin=self.bundle([synthetic(4,3),synthetic(4,3)])
        self.assertFalse(qualify(self.path,pin,required_count=2,dimension=4,individual_rank=3)["unique_reconstruction"])
    def test_006_invalid_projector_rejected(self):
        m=synthetic(4,3);m[0][1]="1/3"
        pin=self.bundle([m,synthetic(4,2)])
        with self.assertRaisesRegex(QualificationHold,"non-symmetric"):
            qualify(self.path,pin,required_count=2,dimension=4,individual_rank=3)
    def test_007_wrong_rank_rejected(self):
        pin=self.bundle([synthetic(4,3),synthetic(4,2)])
        with self.assertRaisesRegex(QualificationHold,"wrong projector rank"):
            qualify(self.path,pin,required_count=2,dimension=4,individual_rank=2)
    def test_008_unverified_float_exponent_rejected(self):
        m=synthetic(4,3);m[0][0]="1e0"
        pin=self.bundle([m,synthetic(4,2)])
        with self.assertRaisesRegex(QualificationHold,"exact rational strings"):
            qualify(self.path,pin,required_count=2,dimension=4,individual_rank=3)

if __name__=="__main__":unittest.main(verbosity=2)
