"""CONVERGENCE-049: synthetic custodian intake, no external governance claim."""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,digest,hashbytes
from custodian049 import ENROLL,DOMAIN,GENESIS,Hold,statement,qualify,Intake

class Server(BaseHTTPRequestHandler):
    raw=b""
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        raw=type(self).raw if self.path in ("/one","/two") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

class Intake049Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.source=p/"048.json";self.enroll=p/"enrollment.json"
        self.signed=p/"acknowledgment.json";self.db=p/"retained.sqlite"
        base={"domain":"convergence.out-of-band-provenance/048",
              "status":"PINNED_PROVENANCE_AND_ADMISSION_MATCHED",
              "external_finality":"HOLD","deployment":"HOLD",
              "administrative_independence":"UNVERIFIED",
              "source_enrollment_sha":"a"*64,"high_enrollment_sha":"b"*64}
        self.source.write_bytes(canonical({**base,"receipt_sha":digest(base)}))
        self.source_sha=hashbytes(self.source.read_bytes())
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pin=hashbytes(bytes.fromhex(self.pub))
        self.identity="external_fixture_049";self.authority="simulated_custodian_049"
        self.enroll.write_bytes(canonical({"schema":ENROLL,"custodian_id":self.identity,
            "authority_domain":self.authority,"public_key_hex":self.pub}))
        self.enroll_sha=hashbytes(self.enroll.read_bytes())
        self.nonce="custodian_049_nonce_000001";self.previous=GENESIS;self.ordinal=1
        self.sign()
    def sign(self,signer=None):
        s=statement(self.ordinal,self.nonce,self.previous,self.source_sha,
                    self.enroll_sha,self.identity,self.authority,self.pin)
        sig=(signer or self.key).sign(canonical(s)).hex()
        doc={"statement":s,"signature_hex":sig}
        doc["receipt_sha256"]=digest(doc)
        self.signed.write_bytes(canonical(doc))
        self.signed_sha=hashbytes(self.signed.read_bytes())
        Server.raw=self.signed.read_bytes()
    def check(self,**changes):
        data=dict(source048_file=self.source,source048_sha=self.source_sha,
            enroll_file=self.enroll,enroll_sha=self.enroll_sha,
            custodian_id=self.identity,authority=self.authority,
            public_pin=self.pin,ack_file=self.signed,ack_sha=self.signed_sha,
            ordinal=self.ordinal,nonce=self.nonce,expected_previous=self.previous,
            url_a=self.url+"/one",host_a="127.0.0.1",url_b=self.url+"/two",
            host_b="127.0.0.1",loopback_test=True)
        data.update(changes);return qualify(**data)
    def test_001_pinned_acknowledgment(self):
        self.assertEqual(self.check()["status"],"SIGNED_CUSTODIAN_READBACK_MATCHED")
    def test_002_independence_remains_unverified(self):
        self.assertEqual(self.check()["administrative_independence"],"UNVERIFIED")
    def test_003_real_loopback_remote_readback(self):
        self.assertEqual(self.check()["receipt_sha256"],json.loads(self.signed.read_bytes())["receipt_sha256"])
    def test_004_changed_source_sha_denied(self):
        with self.assertRaisesRegex(Hold,"048 provenance unavailable"):
            self.check(source048_sha="f"*64)
    def test_005_edited_source_bytes_denied(self):
        self.source.write_bytes(self.source.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"048 provenance unavailable"):
            self.check()
    def test_006_wrong_trusted_key_pin_denied(self):
        with self.assertRaisesRegex(Hold,"pinned key mismatch"):
            self.check(public_pin="f"*64)
    def test_007_missing_enrollment_denied(self):
        self.enroll.unlink()
        with self.assertRaisesRegex(Hold,"enrollment unavailable"):
            self.check()
    def test_008_identity_substitution_denied(self):
        with self.assertRaisesRegex(Hold,"identity substituted"):
            self.check(custodian_id="another_custodian_049")
    def test_009_authority_substitution_denied(self):
        with self.assertRaisesRegex(Hold,"identity substituted"):
            self.check(authority="another_authority_049")
    def test_010_forged_signature_denied(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.check()
    def test_011_stale_predecessor_denied(self):
        with self.assertRaisesRegex(Hold,"statement mismatch"):
            self.check(expected_previous="f"*64)
    def test_012_changed_nonce_denied(self):
        with self.assertRaisesRegex(Hold,"statement mismatch"):
            self.check(nonce="custodian_049_nonce_000002")
    def test_013_changed_original_receipt_denied(self):
        self.signed.write_bytes(self.signed.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed acknowledgment unavailable"):
            self.check()
    def test_014_competing_remote_bytes_denied(self):
        with self.assertRaisesRegex(Hold,"remote acknowledgment unavailable"):
            self.check(url_b=self.url+"/other")
    def test_015_redirect_denied(self):
        with self.assertRaisesRegex(Hold,"remote acknowledgment unavailable"):
            self.check(url_b=self.url+"/redirect")
    def test_016_missing_publication_denied(self):
        with self.assertRaisesRegex(Hold,"remote acknowledgment unavailable"):
            self.check(url_b=self.url+"/missing")
    def test_017_duplicate_url_denied(self):
        with self.assertRaisesRegex(Hold,"duplicate remote"):
            self.check(url_b=self.url+"/one")
    def test_018_first_consumption(self):
        with Intake(self.db,self.pin) as db:
            res=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(res["tip"])["count"],1)
    def test_019_restart_replay_denied(self):
        result=self.check()
        with Intake(self.db,self.pin) as db:first=db.consume(result,GENESIS)
        with Intake(self.db,self.pin) as db:
            with self.assertRaisesRegex(Hold,"competing or stale"):
                db.consume(result,first["tip"])
    def test_020_stale_highwater_denied(self):
        with Intake(self.db,self.pin) as db:
            db.consume(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(GENESIS)
    def test_021_erased_history_denied(self):
        with Intake(self.db,self.pin) as db:
            first=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM records")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(first["tip"])
    def test_022_tampered_signer_refused_on_audit(self):
        with Intake(self.db,self.pin) as db:
            first=db.consume(self.check(),GENESIS)
            record=json.loads(db.db.execute("SELECT body FROM records").fetchone()[0])
            record["signature_hex"]="0"*128
            db.db.execute("UPDATE records SET body=?",(canonical(record),))
            with self.assertRaisesRegex(Hold,"signature invalid"):db.audit(first["tip"])
    def test_023_false_finality_denied(self):
        result=self.check();result["external_finality"]="PASS"
        with Intake(self.db,self.pin) as db:
            with self.assertRaisesRegex(Hold,"non-promoting"):
                db.consume(result,GENESIS)
    def test_024_second_signed_successor(self):
        with Intake(self.db,self.pin) as db:
            first=db.consume(self.check(),GENESIS)
            self.ordinal=2;self.previous=first["tip"];self.nonce="custodian_049_nonce_000002"
            self.sign();second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
if __name__=="__main__":unittest.main(verbosity=2)
