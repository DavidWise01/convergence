"""045 locally controlled signing-key fixtures and real loopback HTTP reads."""
import json,shutil,tempfile,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from runner043 import produce
from compare043 import compare,canonical,digest,hashbytes
from checkpoint044 import GENESIS as SOURCE_GENESIS,exact_checkpoint,verify
from external045 import (ENROLL,GENESIS,Hold,qualify,Consumption,DOMAIN)

class Endpoint(BaseHTTPRequestHandler):
    body=b""
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/first");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        raw=type(self).body if self.path in ("/first","/second") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

class External045Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Endpoint)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        r=Path(t.name);self.a=r/"py312";self.b=r/"py313"
        produce("python_312",self.a);shutil.copytree(self.a,self.b)
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["environment"]="python_313"
        m["python_version"]="3.13.0" if m["python_version"].startswith("3.12") else "3.12.0"
        (self.b/"manifest.json").write_bytes(canonical(m))
        self.comparison=compare(self.a,self.b)
        self.compare_path=r/"comparison.json"
        self.compare_path.write_bytes(canonical(self.comparison))
        self.compare_sha=hashbytes(self.compare_path.read_bytes())
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.en=r/"enrollment.json";self.receipt_path=r/"signed.json";self.db=r/"consumed.sqlite"
        self.witness="fixture_witness_045";self.authority="simulated_organization_045"
        self.enrollment={"schema":ENROLL,"witness_id":self.witness,
                         "authority_domain":self.authority,"public_key_hex":self.pub}
        self.en.write_bytes(canonical(self.enrollment));self.en_sha=hashbytes(self.en.read_bytes())
        self.previous=SOURCE_GENESIS
        self.nonce="external_045_nonce_0001"
        self.sign()
    def sign(self,signer=None,comparison=None):
        comp=comparison or self.comparison
        p=hashbytes(bytes.fromhex(self.pub))
        statement=exact_checkpoint(comp,self.previous,self.nonce,p)
        signed=(signer or self.key).sign(canonical(statement)).hex()
        self.receipt=verify(comp,self.previous,self.nonce,self.pub,p,signed) if signer is None else {
            "statement":statement,"public_key_hex":self.pub,"signature_hex":signed,
            "receipt_sha256":digest({"statement":statement,"public_key_hex":self.pub,"signature_hex":signed})}
        self.receipt_path.write_bytes(canonical(self.receipt))
        self.receipt_sha=hashbytes(self.receipt_path.read_bytes())
        Endpoint.body=self.receipt_path.read_bytes()
    def check(self,url_a=None,url_b=None,nonce=None,previous=None,sha=None,en_sha=None):
        return qualify(self.en,en_sha or self.en_sha,self.witness,self.authority,
            self.receipt_path,sha or self.receipt_sha,
            self.compare_path,self.compare_sha,self.a,self.b,
            previous or self.previous,nonce or self.nonce,
            url_a or self.base+"/first","127.0.0.1",
            url_b or self.base+"/second","127.0.0.1",True)
    def test_001_exact_signed_remote_checkpoint(self):
        result=self.check()
        self.assertEqual(result["status"],"EXACT_SIGNED_REMOTE_CHECKPOINT_MATCHED")
        self.assertEqual(result["independent_finality"],"HOLD")
    def test_002_two_genuine_http_gets(self):
        self.assertEqual(len(self.check()["origin_urls"]),2)
    def test_003_wrong_enrollment_fingerprint(self):
        with self.assertRaisesRegex(Hold,"enrollment exact readback failed"):
            self.check(en_sha="f"*64)
    def test_004_enrollment_identity_substitution(self):
        self.enrollment["witness_id"]="imposter_045"
        self.en.write_bytes(canonical(self.enrollment))
        self.en_sha=hashbytes(self.en.read_bytes())
        with self.assertRaisesRegex(Hold,"substituted enrolled witness"):
            self.check()
    def test_005_enrollment_public_key_substitution(self):
        other=Ed25519PrivateKey.generate()
        self.enrollment["public_key_hex"]=other.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.en.write_bytes(canonical(self.enrollment))
        self.en_sha=hashbytes(self.en.read_bytes())
        with self.assertRaisesRegex(Hold,"enrolled witness public key mismatch"):
            self.check()
    def test_006_wrong_signature_with_valid_receipt_digest(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"checkpoint or historical comparison invalid"):
            self.check()
    def test_007_modified_signed_file_refused(self):
        self.receipt_path.write_bytes(self.receipt_path.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed checkpoint exact readback failed"):
            self.check()
    def test_008_wrong_remote_content_rejected(self):
        with self.assertRaisesRegex(Hold,"remote publication failed"):
            self.check(url_b=self.base+"/changed")
    def test_009_missing_remote_receipt_rejected(self):
        with self.assertRaisesRegex(Hold,"remote publication failed"):
            self.check(url_b=self.base+"/missing")
    def test_010_redirect_rejected(self):
        with self.assertRaisesRegex(Hold,"remote publication failed"):
            self.check(url_b=self.base+"/redirect")
    def test_011_replayed_nonce_rejected(self):
        with self.assertRaisesRegex(Hold,"replayed nonce"):
            self.check(nonce="external_045_nonce_0002")
    def test_012_changed_predecessor_rejected(self):
        with self.assertRaisesRegex(Hold,"predecessor mismatch"):
            self.check(previous="f"*64)
    def test_013_source_comparison_tampered(self):
        self.compare_path.write_bytes(self.compare_path.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"predecessor evidence invalid"):
            self.check()
    def test_014_successful_consumption_and_readback(self):
        with Consumption(self.db) as c:
            result=c.consume(self.check(),GENESIS)
            self.assertEqual(c.audit(result["tip"])["count"],1)
    def test_015_cross_session_replay_denied(self):
        original=self.check()
        with Consumption(self.db) as c: first=c.consume(original,GENESIS)
        with Consumption(self.db) as c:
            with self.assertRaisesRegex(Hold,"consumed external nonce replay"):
                c.consume(original,first["tip"])
    def test_016_highwater_rollback_denied(self):
        with Consumption(self.db) as c:
            result=c.consume(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater mismatch"):
                c.audit(GENESIS)
    def test_017_deleted_history_against_trusted_tip(self):
        with Consumption(self.db) as c:
            result=c.consume(self.check(),GENESIS)
            c.db.execute("DELETE FROM consumed")
            with self.assertRaisesRegex(Hold,"highwater mismatch"):
                c.audit(result["tip"])
    def test_018_tampered_retained_commitment_denied(self):
        with Consumption(self.db) as c:
            result=c.consume(self.check(),GENESIS)
            c.db.execute("UPDATE consumed SET digest=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"retained evidence altered"):
                c.audit(result["tip"])
    def test_019_false_external_finality_promotion_denied(self):
        proof=self.check()
        proof["independent_finality"]="PASS"
        with Consumption(self.db) as c:
            with self.assertRaisesRegex(Hold,"false authority promotion"):
                c.consume(proof,GENESIS)
    def test_020_distinct_url_required(self):
        with self.assertRaisesRegex(Hold,"distinct readback URLs"):
            self.check(url_b=self.base+"/first")
if __name__=="__main__":unittest.main(verbosity=2)
