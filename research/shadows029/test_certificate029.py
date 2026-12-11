import hashlib,json,tempfile,unittest
from fractions import Fraction as F
from pathlib import Path
from certificate029 import Hold,read_bundle,certify,check,determinant
def proj(n,d):
    return [["0" if i==j==d else "1" if i==j else "0" for j in range(n)] for i in range(n)]
class Certificate029Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"matrices.json"
    def save(self,m):
        body={"schema":"convergence.original-projections/1",
              "source":{"repository":"synthetic/test","artifact":"fixture","commit":"synthetic",
                        "original_artifact_sha256":"0"*64},"projections":m}
        self.path.write_text(json.dumps(body))
        return hashlib.sha256(self.path.read_bytes()).hexdigest()
    def test_001_missing_bundle_hold(self):
        with self.assertRaisesRegex(Hold,"unavailable"):read_bundle(self.path,"0"*64,2,4,3)
    def test_002_digest_substitution_hold(self):
        self.save([proj(4,2),proj(4,3)])
        with self.assertRaisesRegex(Hold,"hash mismatch"):read_bundle(self.path,"f"*64,2,4,3)
    def test_003_full_rank_certificate(self):
        s=self.save([proj(4,2),proj(4,3)])
        rows,_=read_bundle(self.path,s,2,4,3);r=certify(rows)
        self.assertEqual(r["joint_rank"],4)
        self.assertEqual(r["certificate"]["kind"],"full-rank-minor")
        self.assertTrue(check(rows,r))
    def test_004_common_kernel_certificate(self):
        s=self.save([proj(4,3),proj(4,3)])
        rows,_=read_bundle(self.path,s,2,4,3);r=certify(rows)
        self.assertEqual(r["common_kernel_dimension"],1)
        self.assertTrue(check(rows,r))
    def test_005_forged_full_rank_minor_denied(self):
        s=self.save([proj(4,2),proj(4,3)])
        rows,_=read_bundle(self.path,s,2,4,3);r=certify(rows)
        r["certificate"]["determinant"]="0"
        with self.assertRaisesRegex(Hold,"determinant invalid"):check(rows,r)
    def test_006_forged_kernel_denied(self):
        s=self.save([proj(4,3),proj(4,3)])
        rows,_=read_bundle(self.path,s,2,4,3);r=certify(rows)
        r["certificate"]["vector"]=["1","0","0","0"]
        with self.assertRaisesRegex(Hold,"nullspace witness invalid"):check(rows,r)
    def test_007_exact_bareiss_fraction(self):
        self.assertEqual(determinant([[F(1,2),F(1,3)],[F(1,4),F(1,5)]]),F(1,60))
    def test_008_nonsymmetric_rejected(self):
        m=proj(4,3);m[0][1]="1/2"
        s=self.save([m,proj(4,2)])
        with self.assertRaisesRegex(Hold,"non-symmetric"):read_bundle(self.path,s,2,4,3)
    def test_009_individual_rank_rejected(self):
        s=self.save([proj(4,2),proj(4,3)])
        with self.assertRaisesRegex(Hold,"wrong individual projector rank"):
            read_bundle(self.path,s,2,4,2)
if __name__=="__main__":unittest.main(verbosity=2)
