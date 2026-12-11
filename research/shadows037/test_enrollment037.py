"""037: signed source/highwater admission using only synthetic fixture keys."""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from enrollment037 import (Hold,ENROLL,canonical,digest,verify,
                           expected_statement,main)

class External037Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name)
        self.en=root/"enroll.json";self.rec=root/"receipt.json"
        self.src=root/"source.bin";self.cert=root/"certificate.bin"
        self.src.write_bytes(b"synthetic-only-source")
        self.cert.write_bytes(b"synthetic-only-certificate")
        self.source_sha=digest(self.src.read_bytes())
        self.certificate_sha=digest(self.cert.read_bytes())
        self.authority="a"*64;self.checkpoint="b"*64
        self.nonce="convergence037-witness-challenge-0001"
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.enrollment={"schema":ENROLL,"witness_id":"fixture-witness-001",
                "public_key_hex":pub,"authority_domain":"simulated-domain-001"}
        self.write_enrollment()
        self.write_receipt()
    def write_enrollment(self):
        self.en.write_bytes(canonical(self.enrollment))
        self.enroll_sha=digest(self.en.read_bytes())
    def write_receipt(self,signer=None,statement=None):
        stmt=statement or expected_statement(self.enrollment,self.source_sha,
                          self.certificate_sha,self.authority,self.checkpoint,self.nonce)
        sig=(signer or self.key).sign(canonical(stmt)).hex()
        self.receipt={"statement":stmt,"signature_hex":sig}
        self.rec.write_bytes(canonical(self.receipt))
        self.receipt_sha=digest(self.rec.read_bytes())
    def check(self):
        return verify(self.en,self.enroll_sha,self.rec,self.receipt_sha,
            self.src,self.source_sha,self.cert,self.certificate_sha,
            self.authority,self.checkpoint,self.nonce)
    def test_001_signed_fixture_verified_with_custody_hold(self):
        r=self.check()
        self.assertEqual(r["status"],"PINNED_WITNESS_SIGNATURE_VALID")
        self.assertEqual(r["external_finality"],"HOLD")
    def test_002_fresh_process_verifier(self):
        args=[sys.executable,str(Path(__file__).with_name("enrollment037.py")),
             str(self.en),self.enroll_sha,str(self.rec),self.receipt_sha,
             str(self.src),self.source_sha,str(self.cert),self.certificate_sha,
             self.authority,self.checkpoint,self.nonce]
        p=subprocess.run(args,capture_output=True,text=True,env=os.environ.copy(),timeout=10)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["independent_domain_control"],"UNVERIFIED")
    def test_003_missing_enrollment_denied(self):
        self.en.unlink()
        with self.assertRaisesRegex(Hold,"enrollment unavailable"):self.check()
    def test_004_unpinned_modified_enrollment_denied(self):
        self.enrollment["witness_id"]="imposter-witness-001"
        self.en.write_bytes(canonical(self.enrollment))
        with self.assertRaisesRegex(Hold,"enrollment digest mismatch"):self.check()
    def test_005_changed_enrollment_with_new_pin_cannot_bind_old_receipt(self):
        self.enrollment["witness_id"]="imposter-witness-001"
        self.write_enrollment()
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()
    def test_006_substituted_signing_key_denied(self):
        self.write_receipt(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_007_source_bytes_tamper_denied(self):
        self.src.write_bytes(b"modified")
        with self.assertRaisesRegex(Hold,"source digest mismatch"):self.check()
    def test_008_certificate_bytes_tamper_denied(self):
        self.cert.write_bytes(b"modified")
        with self.assertRaisesRegex(Hold,"certificate digest mismatch"):self.check()
    def test_009_replayed_nonce_denied(self):
        self.nonce="convergence037-witness-challenge-0002"
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()
    def test_010_stale_checkpoint_denied(self):
        self.checkpoint="c"*64
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()
    def test_011_stale_authority_denied(self):
        self.authority="c"*64
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()
    def test_012_forged_signed_statement_even_with_updated_digest(self):
        self.receipt["statement"]["checkpoint_highwater"]="f"*64
        self.rec.write_bytes(canonical(self.receipt))
        self.receipt_sha=digest(self.rec.read_bytes())
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()
    def test_013_altered_signature_with_updated_receipt_pin(self):
        self.receipt["signature_hex"]="0"*128
        self.rec.write_bytes(canonical(self.receipt))
        self.receipt_sha=digest(self.rec.read_bytes())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_014_missing_original_receipt_denied(self):
        self.rec.unlink()
        with self.assertRaisesRegex(Hold,"receipt unavailable"):self.check()
    def test_015_symlinked_source_denied(self):
        alias=self.src.with_name("alias.bin")
        alias.symlink_to(self.src)
        self.src=alias
        with self.assertRaisesRegex(Hold,"source unavailable or symlink"):self.check()
    def test_016_truncated_public_key_denied_even_with_new_pin(self):
        self.enrollment["public_key_hex"]="a"*32
        self.write_enrollment()
        with self.assertRaisesRegex(Hold,"invalid public key"):self.check()
    def test_017_wrong_trusted_receipt_pin_denied(self):
        self.receipt_sha="f"*64
        with self.assertRaisesRegex(Hold,"receipt digest mismatch"):self.check()
    def test_018_different_signed_domain_denied(self):
        stmt=expected_statement(self.enrollment,self.source_sha,self.certificate_sha,
                                self.authority,self.checkpoint,self.nonce)
        stmt["schema"]="other-domain"
        self.write_receipt(statement=stmt)
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.check()

if __name__=="__main__":unittest.main(verbosity=2)
