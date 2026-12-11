"""CONVERGENCE-053 synthetic signed cross-domain enrollment tests.

Actual HTTP GETs with locally held keys; this does not prove separate governance.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes
from external052 import Ledger as Ledger052,GENESIS as GENESIS052
import test_external052 as prior
from crossdomain053 import GENESIS,Hold,enroll_statement,checkpoint,qualify,Ledger

class Hosted(BaseHTTPRequestHandler):
    assets={}
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/enroll-a");self.end_headers();return
        raw=type(self).assets.get(self.path)
        if raw is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class CrossDomain053Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.Highwater052Tests.setUpClass()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),Hosted)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start();cls.base="http://127.0.0.1:"+str(cls.http.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join(timeout=5)
        prior.Highwater052Tests.tearDownClass()
    def setUp(self):
        self.parent=prior.Highwater052Tests("test_001_signed_reproduced_history")
        self.parent.setUp();self.addCleanup(self.parent.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.source_db=self.root/"052.sqlite"
        with Ledger052(self.source_db,self.parent.pub,self.parent.pubsha) as store:
            self.source_tip=store.consume(self.parent.check(),GENESIS052)["tip"]
        self.admin=Ed25519PrivateKey.generate()
        self.custodian=Ed25519PrivateKey.generate()
        self.apub=pub(self.admin);self.cpub=pub(self.custodian)
        self.apin=hashbytes(bytes.fromhex(self.apub))
        self.cpin=hashbytes(bytes.fromhex(self.cpub))
        self.enroll_file=self.root/"enroll.json"
        self.check_file=self.root/"signed053.json"
        self.ledger_file=self.root/"ledger.sqlite"
        self.enonce="enroll_053_nonce_000001"
        self.nonce="highwater_053_nonce_000001"
        self.previous=GENESIS;self.ordinal=1
        self.sign()
    def source_args(self):
        p=self.parent
        return dict(archive051_args=p.upstream(),archive051_db=p.archive051_db,
            trusted_051_tip=p.trusted051,external_original=p.original,
            external_original_sha=p.original_sha,external_witness_id="fixture_external_custodian_052",
            external_pub=p.pub,external_pub_sha=p.pubsha,ordinal=p.ordinal,
            nonce=p.nonce,expected_052_previous=p.previous,
            url_a=p.url+"/one",host_a="127.0.0.1",
            url_b=p.url+"/two",host_b="127.0.0.1")
    def sign(self,wrong_enroll_key=None,wrong_checkpoint_key=None):
        self.proof052=self.parent.check()
        self.proofsha=hashbytes(canonical(self.proof052))
        e=enroll_statement("fixture_admin_053","authority_source_053",
            "fixture_custodian_053","authority_custodian_053",
            self.cpin,self.enonce)
        self.enroll_file.write_bytes(canonical({"statement":e,"signature_hex":
            (wrong_enroll_key or self.admin).sign(canonical(e)).hex()}))
        self.enroll_sha=hashbytes(self.enroll_file.read_bytes())
        cp=checkpoint(self.ordinal,self.nonce,self.previous,self.proofsha,self.source_tip,
             self.enroll_sha,"fixture_custodian_053","authority_custodian_053",self.cpin)
        self.check_file.write_bytes(canonical({"statement":cp,"signature_hex":
            (wrong_checkpoint_key or self.custodian).sign(canonical(cp)).hex()}))
        self.check_sha=hashbytes(self.check_file.read_bytes())
        Hosted.assets.update({"/enroll-a":self.enroll_file.read_bytes(),
            "/enroll-b":self.enroll_file.read_bytes(),"/check-a":self.check_file.read_bytes(),
            "/check-b":self.check_file.read_bytes()})
    def check(self,**changes):
        data=dict(inputs052=self.source_args(),archive052_path=self.source_db,
            retained052_tip=self.source_tip,admin_public=self.apub,admin_pin=self.apin,
            admin_id="fixture_admin_053",admin_domain="authority_source_053",
            custodian_public=self.cpub,custodian_pin=self.cpin,
            custodian_id="fixture_custodian_053",
            custodian_domain="authority_custodian_053",
            enrollment_path=self.enroll_file,enrollment_sha=self.enroll_sha,
            enrollment_nonce=self.enonce,
            enrollment_url1=self.base+"/enroll-a",enrollment_host1="127.0.0.1",
            enrollment_url2=self.base+"/enroll-b",enrollment_host2="127.0.0.1",
            checkpoint_path=self.check_file,checkpoint_sha=self.check_sha,
            ordinal=self.ordinal,nonce=self.nonce,previous053=self.previous,
            checkpoint_url1=self.base+"/check-a",checkpoint_host1="127.0.0.1",
            checkpoint_url2=self.base+"/check-b",checkpoint_host2="127.0.0.1",
            loopback_test=True)
        data.update(changes);return qualify(**data)
    def ledger(self):return Ledger(self.ledger_file,self.cpub,self.cpin,self.apin)
    def test_001_complete_signed_cross_domain(self):
        self.assertEqual(self.check()["status"],"CROSS_DOMAIN_CHECKPOINT_MATCHED")
    def test_002_scope_remains_hold(self):
        p=self.check()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_003_distinct_keys(self):
        self.assertEqual(len({self.apin,self.cpin,self.parent.pubsha}),3)
    def test_004_missing_052_original(self):
        self.parent.original.unlink()
        with self.assertRaisesRegex(Hold,"complete 052 history invalid"):self.check()
    def test_005_052_trusted_highwater_rollback(self):
        with self.assertRaisesRegex(Hold,"complete 052 history invalid"):
            self.check(retained052_tip="f"*64)
    def test_006_unenrolled_public_key_substitution(self):
        with self.assertRaisesRegex(Hold,"trust-anchor key substitution"):
            self.check(custodian_pin="f"*64)
    def test_007_forged_admin_signature(self):
        self.sign(wrong_enroll_key=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"authentic signature invalid"):self.check()
    def test_008_forged_custodian_signature(self):
        self.sign(wrong_checkpoint_key=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"authentic signature invalid"):self.check()
    def test_009_wrong_enrollment_identity(self):
        with self.assertRaisesRegex(Hold,"signed statement source"):
            self.check(admin_id="different_admin_053")
    def test_010_wrong_nonce(self):
        with self.assertRaisesRegex(Hold,"signed statement source"):
            self.check(nonce="highwater_053_nonce_000002")
    def test_011_competing_source_publication(self):
        with self.assertRaisesRegex(Hold,"remote readback refused"):
            self.check(enrollment_url2=self.base+"/missing")
    def test_012_competing_checkpoint_publication(self):
        with self.assertRaisesRegex(Hold,"remote readback refused"):
            self.check(checkpoint_url2=self.base+"/missing")
    def test_013_same_publication_url(self):
        with self.assertRaisesRegex(Hold,"duplicate remote"):
            self.check(checkpoint_url2=self.base+"/check-a")
    def test_014_tampered_original_checkpoint(self):
        self.check_file.write_bytes(self.check_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original checkpoint missing"):
            self.check()
    def test_015_first_durable_consume(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(r["tip"])["count"],1)
    def test_016_cross_session_replay(self):
        p=self.check()
        with self.ledger() as db:r=db.consume(p,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing"):db.consume(p,r["tip"])
    def test_017_deleted_retained_history(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(r["tip"])
    def test_018_retained_signature_mutation(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            body=json.loads(db.db.execute("SELECT body FROM receipts").fetchone()[0])
            body["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET body=?",(canonical(body),))
            with self.assertRaisesRegex(Hold,"authentic signature invalid"):db.audit(r["tip"])
    def test_019_valid_second_successor(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.previous=r["tip"];self.ordinal=2;self.nonce="highwater_053_nonce_000002"
            self.sign()
            s=db.consume(self.check(),r["tip"])
            self.assertEqual(db.audit(s["tip"])["count"],2)
    def test_020_false_external_finality_refused(self):
        p=self.check();p["external_finality"]="PASS"
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"non-promoting proof"):db.consume(p,GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
