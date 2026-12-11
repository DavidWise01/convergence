import hashlib,io,tempfile,unittest,zipfile,warnings
from pathlib import Path
from intake027 import ingest,Hold,ZIP_SHA
def make(entries):
    output=io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        with zipfile.ZipFile(output,"w") as z:
            for name,body in entries:z.writestr(name,body)
    return output.getvalue()
class Historical027Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"historical.zip"
    def save(self,data):
        self.path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()
    def test_001_missing_archive_holds(self):
        with self.assertRaisesRegex(Hold,"unavailable"):ingest(self.path)
    def test_002_wrong_historical_digest_holds(self):
        self.save(make([("a","b")]))
        with self.assertRaisesRegex(Hold,"digest mismatch"):ingest(self.path,ZIP_SHA)
    def test_003_synthetic_archive_only_identity(self):
        digest=self.save(make([("a","b")]))
        self.assertEqual(ingest(self.path,digest)["hjc125_original_rank"],"HOLD")
    def test_004_mutated_archive_fails(self):
        digest=self.save(make([("a","b")]))
        self.save(make([("a","c")]))
        with self.assertRaisesRegex(Hold,"digest mismatch"):ingest(self.path,digest)
    def test_005_path_traversal_fails(self):
        digest=self.save(make([("../evil","b")]))
        with self.assertRaisesRegex(Hold,"unsafe"):ingest(self.path,digest)
    def test_006_duplicate_name_fails(self):
        digest=self.save(make([("a","b"),("a","c")]))
        with self.assertRaisesRegex(Hold,"duplicate"):ingest(self.path,digest)
    def test_007_invalid_zip_fails(self):
        digest=self.save(b"not a zip")
        with self.assertRaisesRegex(Hold,"invalid ZIP"):ingest(self.path,digest)
    def test_008_empty_zip_fails(self):
        digest=self.save(make([]))
        with self.assertRaisesRegex(Hold,"empty ZIP"):ingest(self.path,digest)
if __name__=="__main__":unittest.main(verbosity=2)
