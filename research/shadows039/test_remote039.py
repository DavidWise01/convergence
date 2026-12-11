"""CONVERGENCE-039 tests use real loopback HTTP, never synthetic remote claims."""
import hashlib,json,threading,tempfile,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from enrollment037 import ENROLL,canonical,digest,expected_statement,Hold
from remote039 import fetch_pinned,compare_remote,qualify,Evidence,GENESIS

class Handler(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/absent":
            self.send_response(404);self.end_headers();return
        raw=type(self).files.get(self.path,b"absent")
        self.send_response(200)
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

class Remote039Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.en=root/"enroll.json";self.rec=root/"receipt.json"
        self.src=root/"src.bin";self.cert=root/"cert.bin";self.db=root/"evidence.sqlite"
        self.src.write_bytes(b"source-fixture-039");self.cert.write_bytes(b"certificate-fixture-039")
        self.ssha=digest(self.src.read_bytes());self.csha=digest(self.cert.read_bytes())
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        enrollment={"schema":ENROLL,"witness_id":"synthetic-witness-039",
                    "public_key_hex":pub,"authority_domain":"simulated-authority-039"}
        self.en.write_bytes(canonical(enrollment));self.ensha=digest(self.en.read_bytes())
        self.authority="a"*64;self.cp="b"*64;self.nonce="convergence039-nonce-0000001"
        statement=expected_statement(enrollment,self.ssha,self.csha,self.authority,self.cp,self.nonce)
        self.rec.write_bytes(canonical({"statement":statement,
                         "signature_hex":self.key.sign(canonical(statement)).hex()}))
        self.rsha=digest(self.rec.read_bytes())
        Handler.files={"/one":self.rec.read_bytes(),"/two":self.rec.read_bytes(),"/wrong":b"forged"}
        self.u1=self.base+"/one";self.u2=self.base+"/two"
    def get(self,url,sha=None,host="127.0.0.1",loopback=True):
        return fetch_pinned(url,sha or self.rsha,[host],allow_loopback_http=loopback)
    def qualify(self,u1=None,u2=None,sha1=None,sha2=None):
        return qualify(self.en,self.ensha,self.rec,self.rsha,self.src,self.ssha,
                       self.cert,self.csha,self.authority,self.cp,self.nonce,
                       u1 or self.u1,sha1 or self.rsha,u2 or self.u2,
                       sha2 or self.rsha,["127.0.0.1"],["127.0.0.1"],True)
    def test_001_real_http_bytes_match(self):
        self.assertEqual(self.get(self.u1),self.rec.read_bytes())
    def test_002_two_real_remote_readbacks_match(self):
        result=self.qualify()
        self.assertEqual(result["status"],"PINNED_HTTPS_READBACK_MATCHED")
        self.assertEqual(result["independent_custody"],"HOLD")
        self.assertFalse(result["evidence"]["claimed_separate_origin_hosts"])
    def test_003_http_forbidden_in_production(self):
        with self.assertRaisesRegex(Hold,"HTTPS required"):
            self.get(self.u1,loopback=False)
    def test_004_host_allowlist_substitution_rejected(self):
        with self.assertRaisesRegex(Hold,"untrusted URL host"):
            self.get(self.u1,host="example.org")
    def test_005_redirect_rejected(self):
        with self.assertRaisesRegex(Hold,"redirect forbidden"):
            self.get(self.base+"/redirect")
    def test_006_404_rejected(self):
        with self.assertRaisesRegex(Hold,"remote retrieval failed"):
            self.get(self.base+"/absent")
    def test_007_remote_body_substitution_rejected(self):
        with self.assertRaisesRegex(Hold,"SHA-256 mismatch"):
            self.get(self.base+"/wrong")
    def test_008_competing_publication_rejected(self):
        with self.assertRaisesRegex(Hold,"SHA-256 mismatch"):
            self.qualify(u2=self.base+"/wrong")
    def test_009_stale_pinned_authority_rejected(self):
        self.authority="c"*64
        with self.assertRaisesRegex(Hold,"binding mismatch"):self.qualify()
    def test_010_mutated_local_source_rejected(self):
        self.src.write_bytes(b"changed")
        with self.assertRaisesRegex(Hold,"source digest mismatch"):self.qualify()
    def test_011_duplicate_remote_resource_rejected(self):
        with self.assertRaisesRegex(Hold,"distinct remote resource"):
            self.qualify(u2=self.u1)
    def test_012_durable_first_consumption(self):
        result=self.qualify()
        with Evidence(self.db) as ledger:
            out=ledger.consume(result,self.nonce,GENESIS)
            self.assertEqual(ledger.audit(out["tip"])["count"],1)
    def test_013_replay_rejected_after_restart(self):
        result=self.qualify()
        with Evidence(self.db) as ledger:out=ledger.consume(result,self.nonce,GENESIS)
        with Evidence(self.db) as ledger:
            with self.assertRaisesRegex(Hold,"nonce replay"):
                ledger.consume(result,self.nonce,out["tip"])
    def test_014_stale_highwater_rejected(self):
        result=self.qualify()
        with Evidence(self.db) as ledger:
            ledger.consume(result,self.nonce,GENESIS)
            with self.assertRaisesRegex(Hold,"highwater mismatch"):
                ledger.consume(result,"convergence039-nonce-0000002",GENESIS)
    def test_015_deleted_history_detected(self):
        result=self.qualify()
        with Evidence(self.db) as ledger:
            out=ledger.consume(result,self.nonce,GENESIS)
            ledger.db.execute("DELETE FROM evidence")
            with self.assertRaisesRegex(Hold,"highwater mismatch"):ledger.audit(out["tip"])
    def test_016_corrupted_evidence_detected(self):
        result=self.qualify()
        with Evidence(self.db) as ledger:
            out=ledger.consume(result,self.nonce,GENESIS)
            ledger.db.execute("UPDATE evidence SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"commitment corrupt"):ledger.audit(out["tip"])
    def test_017_nonqualified_evidence_denied(self):
        with Evidence(self.db) as ledger:
            with self.assertRaisesRegex(Hold,"verification missing"):
                ledger.consume({"status":"FAKE"},self.nonce,GENESIS)
    def test_018_wrong_cert_pin_denied(self):
        self.cert.write_bytes(b"modified certificate")
        with self.assertRaisesRegex(Hold,"certificate digest mismatch"):self.qualify()
if __name__=="__main__":unittest.main(verbosity=2)
