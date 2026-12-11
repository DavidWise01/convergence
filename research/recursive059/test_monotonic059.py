"""CONVERGENCE-059 synthetic signed enrollment and monotonicity tests.

All fixture signers and HTTP publishers are local; independence remains HOLD.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,digest,hashbytes
import test_checkpoint058 as prior
from monotonic059 import Hold,GENESIS,enrollment_statement,statement,qualify,Ledger

class Publisher(BaseHTTPRequestHandler):
    blobs={}
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/enroll-a");self.end_headers();return
        raw=type(self).blobs.get(self.path)
        if raw is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

def pub(private):return private.public_key().public_bytes(
    serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class Monotonic059Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.Checkpoint058Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Publisher)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        prior.Checkpoint058Tests.tearDownClass()
    def setUp(self):
        self.f=prior.Checkpoint058Tests("test_001_signed_prebegin_checkpoint")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        r=Path(t.name)
        self.enroll_file=r/"enroll059.json";self.check_file=r/"checkpoint059.json"
        self.db=r/"retained059.sqlite"
        self.admin=Ed25519PrivateKey.generate()
        self.witness=Ed25519PrivateKey.generate()
        self.apub=pub(self.admin);self.wpub=pub(self.witness)
        self.apin=hashbytes(bytes.fromhex(self.apub))
        self.wpin=hashbytes(bytes.fromhex(self.wpub))
        self.enonce="enrollment_059_nonce_000001"
        self.nonce="monotonic_059_nonce_000001";self.ordinal=1;self.previous=GENESIS
        self.sign()
    def upstream(self):
        f=self.f
        return dict(boundary_args=f.current_args,original_file=f.path,
            original_sha=f.sha,witness_id="fixture_highwater_058",
            witness_public=f.pub,witness_pin=f.pin,ordinal=1,
            nonce=f.nonce,previous=f.previous,
            remote_a=f.url+"/one",host_a="127.0.0.1",
            remote_b=f.url+"/two",host_b="127.0.0.1")
    def sign(self,admin_signer=None,witness_signer=None):
        prior_proof=self.f.check()
        e=enrollment_statement("fixture_admin_059","authority_source_059",
            "fixture_monotonic_059","authority_witness_059",
            self.wpin,self.apin,self.enonce)
        original={"statement":e,"public_key_hex":self.apub,
                  "signature_hex":(admin_signer or self.admin).sign(canonical(e)).hex()}
        original["receipt_sha"]=digest(original)
        self.enroll_file.write_bytes(canonical(original))
        self.enroll_sha=hashbytes(self.enroll_file.read_bytes())
        s=statement(self.ordinal,self.nonce,self.previous,self.enroll_sha,
            hashbytes(canonical(prior_proof)),prior_proof["original058_sha"],
            prior_proof["recovered_tip"],self.apin,self.wpin,"fixture_monotonic_059")
        original={"statement":s,"public_key_hex":self.wpub,
                  "signature_hex":(witness_signer or self.witness).sign(canonical(s)).hex()}
        original["receipt_sha"]=digest(original)
        self.check_file.write_bytes(canonical(original))
        self.check_sha=hashbytes(self.check_file.read_bytes())
        Publisher.blobs.update({"/enroll-a":self.enroll_file.read_bytes(),
            "/enroll-b":self.enroll_file.read_bytes(),
            "/check-a":self.check_file.read_bytes(),
            "/check-b":self.check_file.read_bytes()})
    def check(self,**kwargs):
        data=dict(inputs058=self.upstream(),
            enrollment_file=self.enroll_file,enrollment_sha=self.enroll_sha,
            enrollment_nonce=self.enonce,
            authority_id="fixture_admin_059",authority_domain="authority_source_059",
            authority_pub=self.apub,authority_pin=self.apin,
            witness_id="fixture_monotonic_059",witness_domain="authority_witness_059",
            witness_pub=self.wpub,witness_pin=self.wpin,
            enrollment_url_a=self.base+"/enroll-a",enrollment_host_a="127.0.0.1",
            enrollment_url_b=self.base+"/enroll-b",enrollment_host_b="127.0.0.1",
            checkpoint_file=self.check_file,checkpoint_sha=self.check_sha,
            ordinal=self.ordinal,nonce=self.nonce,previous059=self.previous,
            checkpoint_url_a=self.base+"/check-a",checkpoint_host_a="127.0.0.1",
            checkpoint_url_b=self.base+"/check-b",checkpoint_host_b="127.0.0.1",
            loopback_test=True)
        data.update(kwargs);return qualify(**data)
    def ledger(self):return Ledger(self.db,self.wpub,self.wpin,self.apin)
    def test_001_signed_058_and_059(self):
        self.assertEqual(self.check()["status"],"SIGNED_MONOTONIC_CHECKPOINT_MATCHED")
    def test_002_three_distinct_signing_pins(self):
        self.assertEqual(len({self.apin,self.wpin,self.f.pin}),3)
    def test_003_independent_custody_not_claimed(self):
        p=self.check()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_004_missing_original_058(self):
        self.f.path.unlink()
        with self.assertRaisesRegex(Hold,"original 058 qualification failed"):self.check()
    def test_005_wrong_witness_pin(self):
        with self.assertRaisesRegex(Hold,"substituted public key fingerprint"):
            self.check(witness_pin="f"*64)
    def test_006_wrong_authority_pin(self):
        with self.assertRaisesRegex(Hold,"substituted public key fingerprint"):
            self.check(authority_pin="f"*64)
    def test_007_forged_enrollment(self):
        self.sign(admin_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_008_forged_checkpoint(self):
        self.sign(witness_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_009_substituted_witness_identity(self):
        with self.assertRaisesRegex(Hold,"original signed statement substituted"):
            self.check(witness_id="imposter_witness_059")
    def test_010_stale_predecessor(self):
        with self.assertRaisesRegex(Hold,"original signed statement substituted"):
            self.check(previous059="f"*64)
    def test_011_stale_nonce(self):
        with self.assertRaisesRegex(Hold,"original signed statement substituted"):
            self.check(nonce="monotonic_059_nonce_000002")
    def test_012_missing_enrollment_original(self):
        self.enroll_file.unlink()
        with self.assertRaisesRegex(Hold,"original enrollment unavailable"):self.check()
    def test_013_missing_checkpoint_original(self):
        self.check_file.unlink()
        with self.assertRaisesRegex(Hold,"original checkpoint unavailable"):self.check()
    def test_014_competing_publication(self):
        with self.assertRaisesRegex(Hold,"original publication unavailable"):
            self.check(checkpoint_url_b=self.base+"/missing")
    def test_015_duplicate_publication(self):
        with self.assertRaisesRegex(Hold,"duplicate publication"):
            self.check(checkpoint_url_b=self.base+"/check-a")
    def test_016_first_monotonic_consume(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_017_cross_session_replay(self):
        p=self.check()
        with self.ledger() as db:r=db.consume(p,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing"):db.consume(p,r["tip"])
    def test_018_backward_highwater(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(GENESIS)
    def test_019_erased_retained_history(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(out["tip"])
    def test_020_changed_retained_signature(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            rec=json.loads(db.db.execute("SELECT original FROM receipts").fetchone()[0])
            rec["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET original=?",(canonical(rec),))
            with self.assertRaisesRegex(Hold,"signature invalid"):db.audit(out["tip"])
    def test_021_two_signed_successors(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.previous=first["tip"];self.ordinal=2;self.nonce="monotonic_059_nonce_000002"
            self.sign()
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_022_false_promotion(self):
        p=self.check();p["external_finality"]="PASS"
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"nonpromoting"):db.consume(p,GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
