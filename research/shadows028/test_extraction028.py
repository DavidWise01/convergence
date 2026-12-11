"""Eight exact synthetic ZIP/member tests. Original HJC data not included."""
import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from extraction028 import Hold,inspect,verify_and_qualify

def sha(content):return hashlib.sha256(content).hexdigest()
def projection(n,axis):
    return [["1" if i==j and i!=axis else "0" for j in range(n)] for i in range(n)]

class Extraction028Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.archive=self.dir/"archive.zip"
        self.selector=self.dir/"selector.json"
        self.bundle={
            "schema":"convergence.original-projections/1",
            "source":{"repository":"test/synthetic","artifact":"test-matrices",
                      "commit":"synthetic","original_artifact_sha256":""},
            "projections":[projection(4,3),projection(4,2)]}
    def make(self,entries=None,selected="original.json"):
        # The synthetic bundle source's archival SHA cannot self-identify the
        # containing ZIP (circular hash). Use a fixture-specific relaxed check
        # for provenance only in tests that stop before successful qualification.
        if entries is None:entries=[(selected,b'{}')]
        data=io.BytesIO()
        with zipfile.ZipFile(data,"w") as z:
            for name,body in entries:z.writestr(name,body)
        original=data.getvalue()
        self.archive.write_bytes(original)
        select={"schema":"convergence.original-member-selection/1",
                "member":selected,
                "member_sha256":sha(entries[0][1]),
                "source_repo":"test/synthetic","source_commit":"synthetic"}
        self.selector.write_text(json.dumps(select))
        return sha(original),sha(self.selector.read_bytes())
    def test_001_missing_archive_holds(self):
        with self.assertRaisesRegex(Hold,"missing"):
            inspect(self.archive,self.selector,"0"*64)
    def test_002_mismatched_zip_digest_denied(self):
        _,sel=self.make()
        with self.assertRaisesRegex(Hold,"historical archive SHA-256 mismatch"):
            inspect(self.archive,self.selector,sel,"f"*64)
    def test_003_unpinned_selector_denied(self):
        arc,_=self.make()
        with self.assertRaisesRegex(Hold,"selector SHA-256 mismatch"):
            inspect(self.archive,self.selector,"f"*64,arc)
    def test_004_member_digest_substitution_denied(self):
        arc,sel=self.make()
        value=json.loads(self.selector.read_text());value["member_sha256"]="f"*64
        self.selector.write_text(json.dumps(value));sel=sha(self.selector.read_bytes())
        with self.assertRaisesRegex(Hold,"selected member SHA-256 mismatch"):
            inspect(self.archive,self.selector,sel,arc)
    def test_005_absent_member_denied(self):
        arc,sel=self.make()
        value=json.loads(self.selector.read_text());value["member"]="absent.json"
        self.selector.write_text(json.dumps(value));sel=sha(self.selector.read_bytes())
        with self.assertRaisesRegex(Hold,"member absent"):
            inspect(self.archive,self.selector,sel,arc)
    def test_006_traversal_denied(self):
        arc,sel=self.make(entries=[("../outside",b"hi")],selected="../outside")
        with self.assertRaisesRegex(Hold,"unsafe"):
            inspect(self.archive,self.selector,sel,arc)
    def test_007_nonbundle_member_denied(self):
        arc,sel=self.make()
        with self.assertRaisesRegex(Hold,"projection bundle schema"):
            inspect(self.archive,self.selector,sel,arc)
    def test_008_sha_pinned_bytes_still_need_provenance(self):
        # Hash-matched original-like bundle is not necessarily a genuine
        # historical artifact. Source identity must not be invented.
        payload=json.dumps(self.bundle).encode()
        arc,sel=self.make(entries=[("original.json",payload)])
        with self.assertRaisesRegex(Hold,"source provenance inconsistent"):
            verify_and_qualify(self.archive,self.selector,sel,arc,2,4,3)

    def test_009_exact_fixture_projectors_qualify_without_historical_claim(self):
        self.bundle["source"]["original_artifact_sha256"]="a"*64
        content=json.dumps(self.bundle).encode()
        arc,sel=self.make(entries=[("original.json",content)])
        result=verify_and_qualify(self.archive,self.selector,sel,arc,2,4,3)
        self.assertEqual(result["joint_rank"],4)
        self.assertEqual(result["common_kernel_dimension"],0)
        self.assertEqual(result["status"],"FIXTURE_EXACT_JOINT_RANK")

if __name__=="__main__":unittest.main(verbosity=2)
