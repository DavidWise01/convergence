"""CONVERGENCE-038 synthetic publications; no independent custodian implied."""
import json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from enrollment037 import ENROLL,canonical,digest,expected_statement,Hold
from publication038 import qualify,Consumption,GENESIS,compare

class Publication038Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name)
        self.en=root/"enrollment.json";self.rec=root/"receipt.json"
        self.src=root/"original.bin";self.cert=root/"certificate.bin"
        self.snap_a=root/"snapshot-a.json";self.snap_b=root/"snapshot-b.json"
        self.db=root/"consume.sqlite"
        self.src.write_bytes(b"synthetic-source-038")
        self.cert.write_bytes(b"synthetic-certificate-038")
        self.srcsha=digest(self.src.read_bytes());self.certsha=digest(self.cert.read_bytes())
        self.auth="a"*64;self.high="b"*64;self.nonce="convergence038-one-use-000001"
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.enrollment={"schema":ENROLL,"witness_id":"synthetic-witness-038",
                         "public_key_hex":pub,"authority_domain":"fixture-domain-038"}
        self.save_enroll()
        self.write_receipt()
        self.write_snapshot(self.snap_a,"https://fixture-a.example/receipt")
        self.write_snapshot(self.snap_b,"https://fixture-b.example/receipt")
    def save_enroll(self):
        self.en.write_bytes(canonical(self.enrollment));self.en_sha=digest(self.en.read_bytes())
    def write_receipt(self,signer=None):
        stmt=expected_statement(self.enrollment,self.srcsha,self.certsha,self.auth,
                                self.high,self.nonce)
        self.rec.write_bytes(canonical({"statement":stmt,
            "signature_hex":(signer or self.key).sign(canonical(stmt)).hex()}))
        self.rec_sha=digest(self.rec.read_bytes())
    def write_snapshot(self,path,label,content=None):
        receipt=self.rec.read_bytes() if content is None else content
        body={"schema":"convergence.publication-readback/038",
              "origin_label":label,"receipt_sha256":digest(receipt),
              "receipt_hex":receipt.hex()}
        path.write_bytes(canonical(body))
        return digest(path.read_bytes())
    def pins(self):
        return digest(self.snap_a.read_bytes()),digest(self.snap_b.read_bytes())
    def qualify(self,pina=None,pinb=None):
        a,b=self.pins()
        return qualify(self.en,self.en_sha,self.rec,self.rec_sha,
                       self.src,self.srcsha,self.cert,self.certsha,
                       self.auth,self.high,self.nonce,self.snap_a,
                       pina or a,self.snap_b,pinb or b)
    def test_001_two_exact_publication_readbacks(self):
        result=self.qualify()
        self.assertEqual(result["status"],"TWO_PINNED_PUBLICATION_READBACKS")
        self.assertEqual(result["external_finality"],"HOLD")
    def test_002_distinct_origin_labels_required(self):
        self.write_snapshot(self.snap_b,"https://fixture-a.example/receipt")
        with self.assertRaisesRegex(Hold,"separate publication"):
            self.qualify()
    def test_003_missing_second_snapshot_denied(self):
        a,b=self.pins()
        self.snap_b.unlink()
        with self.assertRaisesRegex(Hold,"unavailable"):
            qualify(self.en,self.en_sha,self.rec,self.rec_sha,
                    self.src,self.srcsha,self.cert,self.certsha,
                    self.auth,self.high,self.nonce,self.snap_a,a,self.snap_b,b)
    def test_004_stale_snapshot_pin_rejected(self):
        with self.assertRaisesRegex(Hold,"digest mismatch"):
            self.qualify(pina="f"*64)
    def test_005_competing_publication_readback_rejected(self):
        self.write_snapshot(self.snap_b,"https://fixture-b.example/receipt",b"fabricated")
        with self.assertRaisesRegex(Hold,"competing publication"):
            self.qualify()
    def test_006_edited_snapshot_body_rejected(self):
        self.snap_b.write_bytes(self.snap_b.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"noncanonical"):
            self.qualify()
    def test_007_published_receipt_wrong_pin_rejected(self):
        obj=json.loads(self.snap_a.read_bytes())
        obj["receipt_sha256"]="f"*64
        self.snap_a.write_bytes(canonical(obj))
        with self.assertRaisesRegex(Hold,"byte mismatch"):
            self.qualify()
    def test_008_modified_original_receipt_denied(self):
        self.rec.write_bytes(self.rec.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"receipt digest mismatch"):
            self.qualify()
    def test_009_source_substitution_denied(self):
        self.src.write_bytes(b"substituted")
        with self.assertRaisesRegex(Hold,"source digest mismatch"):
            self.qualify()
    def test_010_stale_authority_pin_denied(self):
        self.auth="c"*64
        with self.assertRaisesRegex(Hold,"binding mismatch"):
            self.qualify()
    def test_011_invalid_signature_with_pinned_publications_denied(self):
        self.write_receipt(Ed25519PrivateKey.generate())
        self.write_snapshot(self.snap_a,"https://fixture-a.example/receipt")
        self.write_snapshot(self.snap_b,"https://fixture-b.example/receipt")
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.qualify()
    def test_012_durable_first_consumption(self):
        proof=self.qualify()
        with Consumption(self.db) as c:
            entry=c.consume(proof,self.nonce,GENESIS)
            self.assertEqual(c.audit(entry["tip"])["count"],1)
    def test_013_cross_session_consumed_nonce_rejected(self):
        proof=self.qualify()
        with Consumption(self.db) as c:entry=c.consume(proof,self.nonce,GENESIS)
        with Consumption(self.db) as c:
            with self.assertRaisesRegex(Hold,"nonce replay"):
                c.consume(proof,self.nonce,entry["tip"])
    def test_014_stale_consumer_highwater_denied(self):
        proof=self.qualify()
        with Consumption(self.db) as c:
            c.consume(proof,self.nonce,GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                c.consume(proof,"convergence038-one-use-000002",GENESIS)
    def test_015_deleted_consumption_history_detected(self):
        proof=self.qualify()
        with Consumption(self.db) as c:
            entry=c.consume(proof,self.nonce,GENESIS)
            c.db.execute("DELETE FROM consumed")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                c.audit(entry["tip"])
    def test_016_tampered_retained_hash_detected(self):
        proof=self.qualify()
        with Consumption(self.db) as c:
            entry=c.consume(proof,self.nonce,GENESIS)
            c.db.execute("UPDATE consumed SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"commitment mismatch"):
                c.audit(entry["tip"])
    def test_017_nonqualified_verdict_refused(self):
        with Consumption(self.db) as c:
            with self.assertRaisesRegex(Hold,"unqualified publication"):
                c.consume({"status":"UNVERIFIED"},self.nonce,GENESIS)
    def test_018_different_nonce_second_entry_retains_predecessor(self):
        proof=self.qualify()
        with Consumption(self.db) as c:
            first=c.consume(proof,self.nonce,GENESIS)
            second=c.consume(proof,"convergence038-one-use-000002",first["tip"])
            self.assertEqual(c.audit(second["tip"])["count"],2)
            self.assertEqual(second["external_finality"],"HOLD")
if __name__=="__main__":unittest.main(verbosity=2)
