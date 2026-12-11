"""CONVERGENCE-030: independent replay and mutation regression."""
import hashlib,json,tempfile,unittest
from pathlib import Path
from replay030 import replay,Hold
# Imported ONLY in fixtures: independent replay030 NEVER imports producer029.
from certificate029 import read_bundle,certify

def sha(b):return hashlib.sha256(b).hexdigest()
def projector(n,discard):
    return [["0" if i==j==discard else "1" if i==j else "0"
             for j in range(n)] for i in range(n)]
class Replay030Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/"original.json"
        self.cert=Path(tmp.name)/"certificate.json"
        self.source=None
        self.source_pin=None
        self.cert_pin=None
    def fixture(self,discards=(2,3)):
        self.source={"schema":"convergence.original-projections/1",
          "source":{"repository":"synthetic/test","artifact":"fixture","commit":"synthetic",
                    "original_artifact_sha256":"0"*64},
          "projections":[projector(4,d) for d in discards]}
        b=json.dumps(self.source,sort_keys=True).encode()
        self.src.write_bytes(b);self.source_pin=sha(b)
        rows,provenance=read_bundle(self.src,self.source_pin,2,4,3)
        document=certify(rows)
        document.update(source=provenance,bundle_sha256=self.source_pin)
        self.save_cert(document)
        return document
    def save_cert(self,document):
        b=json.dumps(document,sort_keys=True).encode()
        self.cert.write_bytes(b);self.cert_pin=sha(b)
    def replay(self):
        return replay(self.src,self.source_pin,self.cert,self.cert_pin,2,4,3)
    def test_001_valid_complementary_source_full_rank(self):
        self.fixture()
        self.assertEqual(self.replay()["joint_rank"],4)
    def test_002_valid_shared_kernel(self):
        self.fixture((3,3))
        self.assertEqual(self.replay()["common_kernel_dimension"],1)
    def test_003_missing_source_denied(self):
        self.fixture();self.src.unlink()
        with self.assertRaisesRegex(Hold,"unavailable"):self.replay()
    def test_004_source_mutation_denied(self):
        self.fixture();self.src.write_bytes(self.src.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"source digest mismatch"):self.replay()
    def test_005_certificate_mutation_denied(self):
        self.fixture();self.cert.write_bytes(self.cert.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"certificate digest mismatch"):self.replay()
    def test_006_forged_determinant_with_new_digest_denied(self):
        doc=self.fixture()
        doc["certificate"]["determinant"]="0"
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"determinant substitution"):self.replay()
    def test_007_forged_row_indices_with_new_digest_denied(self):
        doc=self.fixture()
        doc["certificate"]["row_indices"]=[0,0,1,2]
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"minor index substitution"):self.replay()
    def test_008_forged_kernel_with_new_digest_denied(self):
        doc=self.fixture((3,3))
        doc["certificate"]["vector"]=["1","0","0","0"]
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"kernel vector substitution"):self.replay()
    def test_009_forged_exact_nullity_with_new_digest_denied(self):
        doc=self.fixture((3,3))
        doc["common_kernel_dimension"]=2
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"rank claim mismatch"):self.replay()
    def test_010_forged_source_binding_denied(self):
        doc=self.fixture()
        doc["source"]["commit"]="altered"
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"source binding mismatch"):self.replay()
    def test_011_forged_full_rank_claim_denied(self):
        doc=self.fixture((3,3))
        doc["joint_rank"]=4
        doc["common_kernel_dimension"]=0
        doc["unique_reconstruction"]=True
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"rank claim mismatch"):self.replay()
    def test_012_projection_shape_rejected_even_with_fresh_pins(self):
        self.fixture()
        self.source["projections"][0][0].pop()
        b=json.dumps(self.source,sort_keys=True).encode()
        self.src.write_bytes(b);self.source_pin=sha(b)
        doc=json.loads(self.cert.read_bytes())
        doc["bundle_sha256"]=self.source_pin
        self.save_cert(doc)
        with self.assertRaisesRegex(Hold,"projection shape mismatch"):self.replay()

if __name__=="__main__":unittest.main(verbosity=2)
