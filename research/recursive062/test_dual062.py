"""CONVERGENCE-062 dual-061 original custody and append-only succession tests.

Locally generated cryptographic fixtures do not prove independent governance.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from enrollment061 import enrollment,checkpoint
import test_enrollment061 as old
from dual062 import GENESIS,Hold,qualify,Ledger

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
class PubServer(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*x):pass
    def do_GET(self):
        b=type(self).files.get(self.path)
        if b is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(b)))
        self.end_headers();self.wfile.write(b)

class Dual062Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old.Enrollment061Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),PubServer)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start();cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        old.Enrollment061Tests.tearDownClass()
    def setUp(self):
        self.f=old.Enrollment061Tests("test_001_full_original_chain")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);r=Path(t.name)
        self.db=r/"dual.sqlite";self.enroll=r/"enroll-b.json";self.cp=r/"cp-b.json"
        self.admin=Ed25519PrivateKey.generate();self.witness=Ed25519PrivateKey.generate()
        self.apub=pub(self.admin);self.wpub=pub(self.witness)
        self.apin=hashbytes(bytes.fromhex(self.apub));self.wpin=hashbytes(bytes.fromhex(self.wpub))
        self.previous=GENESIS;self.nonce="dual_062_nonce_000001";self.ordinal=1
        self.sign_b()
    def a(self):return dict(inputs060=self.f.upstream(),archive060_path=self.f.archive,
          trusted060_tip=self.f.tip,authority_pub=self.f.apub,authority_pin=self.f.apin,
          authority_id="fixture_enroller_061",authority_domain="authority_enrollment_061",
          custodian_pub=self.f.wpub,custodian_pin=self.f.wpin,
          custodian_id="fixture_external_witness_061",custodian_domain="authority_witness_061",
          enrollment_path=self.f.enroll_file,enrollment_sha=self.f.enroll_sha,
          enrollment_nonce="enrollment_061_nonce_000001",
          enroll_url1=self.f.base+"/enroll1",enroll_host1="127.0.0.1",
          enroll_url2=self.f.base+"/enroll2",enroll_host2="127.0.0.1",
          checkpoint_path=self.f.cp_file,checkpoint_sha=self.f.cp_sha,
          ordinal=1,nonce=self.f.nonce,
          checkpoint_url1=self.f.base+"/cp1",checkpoint_host1="127.0.0.1",
          checkpoint_url2=self.f.base+"/cp2",checkpoint_host2="127.0.0.1")
    def sign_b(self,signer=None,other_tip=None):
        f=self.f;proof=f.parent.check()
        e=enrollment("second_enroller_062","different_enrollment_062",
             "second_custodian_062","different_custodian_062",
             self.wpin,self.apin,"second_enrollment_nonce_062")
        rec={"statement":e,"public_key_hex":self.apub,
             "signature_hex":self.admin.sign(canonical(e)).hex()}
        rec["receipt_sha"]=digest(rec)
        self.enroll.write_bytes(canonical(rec));self.esha=hashbytes(self.enroll.read_bytes())
        s=checkpoint(1,"second_checkpoint_nonce_062",hashbytes(canonical(proof)),
             other_tip or f.tip,self.esha,self.wpin,proof["original060_sha"])
        rec={"statement":s,"public_key_hex":self.wpub,
             "signature_hex":(signer or self.witness).sign(canonical(s)).hex()}
        rec["receipt_sha"]=digest(rec)
        self.cp.write_bytes(canonical(rec));self.csha=hashbytes(self.cp.read_bytes())
        PubServer.files.update({"/enroll1":self.enroll.read_bytes(),"/enroll2":self.enroll.read_bytes(),
                                "/cp1":self.cp.read_bytes(),"/cp2":self.cp.read_bytes()})
    def b(self):
        a=self.a()
        a.update(authority_pub=self.apub,authority_pin=self.apin,
          authority_id="second_enroller_062",authority_domain="different_enrollment_062",
          custodian_pub=self.wpub,custodian_pin=self.wpin,
          custodian_id="second_custodian_062",custodian_domain="different_custodian_062",
          enrollment_path=self.enroll,enrollment_sha=self.esha,
          enrollment_nonce="second_enrollment_nonce_062",
          enroll_url1=self.url+"/enroll1",enroll_url2=self.url+"/enroll2",
          checkpoint_path=self.cp,checkpoint_sha=self.csha,
          nonce="second_checkpoint_nonce_062",
          checkpoint_url1=self.url+"/cp1",checkpoint_url2=self.url+"/cp2")
        return a
    def check(self,**updates):
        args=dict(source_a=self.a(),source_b=self.b(),ordinal=self.ordinal,
                  nonce=self.nonce,predecessor=self.previous,loopback_test=True)
        args.update(updates);return qualify(**args)
    def ledger(self):return Ledger(self.db,self.f.wpub,self.f.wpin,self.wpub,self.wpin)
    def test_001_dual_origins_match(self):
        self.assertEqual(self.check()["status"],"DUAL_ORIGINALS_RECONCILED")
    def test_002_five_distinct_keys(self):
        x=self.check()
        self.assertNotEqual(x["custodian_a_key_sha"],x["custodian_b_key_sha"])
    def test_003_independent_finality_hold(self):
        x=self.check()
        self.assertEqual((x["independent_custody"],x["external_finality"],x["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_004_second_original_missing(self):
        self.cp.unlink()
        with self.assertRaisesRegex(Hold,"original signed custodian evidence failed"):self.check()
    def test_005_second_signature_forged(self):
        self.sign_b(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"original signed custodian evidence failed"):self.check()
    def test_006_competing_retained_tip(self):
        b=self.b();b["trusted060_tip"]="f"*64
        with self.assertRaisesRegex(Hold,"competing upstream"):
            self.check(source_b=b)
    def test_007_competing_signed_highwater(self):
        self.sign_b(other_tip="f"*64)
        with self.assertRaisesRegex(Hold,"original signed custodian evidence failed"):self.check()
    def test_008_duplicate_custodian_pin(self):
        b=self.b();b["custodian_pin"]=self.f.wpin
        with self.assertRaisesRegex(Hold,"five distinct key fingerprints"):
            self.check(source_b=b)
    def test_009_missing_first_original(self):
        self.f.cp_file.unlink()
        with self.assertRaisesRegex(Hold,"original signed custodian evidence failed"):self.check()
    def test_010_first_retained_receipt(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(r["tip"])["count"],1)
    def test_011_restart_replay_rejected(self):
        proof=self.check()
        with self.ledger() as db:r=db.consume(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing predecessor"):
                db.consume(proof,r["tip"])
    def test_012_retained_history_erasure(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback or fork"):db.audit(r["tip"])
    def test_013_retained_second_signature_tampered(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            p=json.loads(db.db.execute("SELECT original FROM receipts").fetchone()[0])
            p["checkpoint_b_original"]["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET original=?",(canonical(p),))
            with self.assertRaises(Hold):db.audit(r["tip"])
    def test_014_valid_second_successor(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.ordinal=2;self.nonce="dual_062_nonce_000002";self.previous=r["tip"]
            nxt=db.consume(self.check(),r["tip"])
            self.assertEqual(db.audit(nxt["tip"])["count"],2)
    def test_015_stale_predecessor(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.ordinal=2;self.nonce="dual_062_nonce_000002"
            with self.assertRaisesRegex(Hold,"stale or competing predecessor"):
                db.consume(self.check(),r["tip"])
    def test_016_false_finality_promotion(self):
        p=self.check();p["external_finality"]="PASS"
        with self.ledger() as db:
            with self.assertRaises(Hold):db.consume(p,GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
