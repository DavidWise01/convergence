"""CONVERGENCE-054 synthetic independent-restart gate tests.

Three local fixture keys prove signature logic, not outside governance.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes
from crossdomain053 import Ledger as Ledger053,GENESIS as GENESIS053
import test_crossdomain053 as prior
from restart054 import GENESIS,Hold,identity_statement,checkpoint,qualify,Ledger

class Server(BaseHTTPRequestHandler):
    items={}
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/identity-a");self.end_headers();return
        value=type(self).items.get(self.path)
        if value is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(value)))
        self.end_headers();self.wfile.write(value)

def pub(k):return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class Restart054Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.CrossDomain053Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        prior.CrossDomain053Tests.tearDownClass()
    def setUp(self):
        self.parent=prior.CrossDomain053Tests("test_001_complete_signed_cross_domain")
        self.parent.setUp();self.addCleanup(self.parent.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        r=Path(t.name)
        self.db053=r/"original053.sqlite"
        with Ledger053(self.db053,self.parent.cpub,self.parent.cpin,self.parent.apin) as store:
            self.trusted053=store.consume(self.parent.check(),GENESIS053)["tip"]
        self.issuer=Ed25519PrivateKey.generate()
        self.recovery=Ed25519PrivateKey.generate()
        self.issuer_pub=pub(self.issuer);self.recovery_pub=pub(self.recovery)
        self.issuer_pin=hashbytes(bytes.fromhex(self.issuer_pub))
        self.recovery_pin=hashbytes(bytes.fromhex(self.recovery_pub))
        self.identity_file=r/"signed-identity.json"
        self.restart_file=r/"signed-restart.json"
        self.registry=r/"recovery.sqlite"
        self.identity_nonce="identity_054_nonce_000001"
        self.nonce="restart_054_nonce_000001";self.ordinal=1;self.previous=GENESIS
        self.sign()
    def inputs053(self):
        p=self.parent
        return dict(inputs052=p.source_args(),archive052_path=p.source_db,
            retained052_tip=p.source_tip,admin_public=p.apub,admin_pin=p.apin,
            admin_id="fixture_admin_053",admin_domain="authority_source_053",
            custodian_public=p.cpub,custodian_pin=p.cpin,
            custodian_id="fixture_custodian_053",
            custodian_domain="authority_custodian_053",
            enrollment_path=p.enroll_file,enrollment_sha=p.enroll_sha,
            enrollment_nonce=p.enonce,
            enrollment_url1=p.base+"/enroll-a",enrollment_host1="127.0.0.1",
            enrollment_url2=p.base+"/enroll-b",enrollment_host2="127.0.0.1",
            checkpoint_path=p.check_file,checkpoint_sha=p.check_sha,
            ordinal=p.ordinal,nonce=p.nonce,previous053=p.previous,
            checkpoint_url1=p.base+"/check-a",checkpoint_host1="127.0.0.1",
            checkpoint_url2=p.base+"/check-b",checkpoint_host2="127.0.0.1")
    def sign(self,identity_signer=None,recovery_signer=None,identity_changes=None,checkpoint_changes=None):
        p=self.parent;proof=p.check()
        self.proof_sha=hashbytes(canonical(proof))
        identity=identity_statement("fixture_issuer_054","outside_claim_054",
            "fixture_admin_053","authority_source_053",p.apin,
            self.recovery_pin,self.identity_nonce)
        if identity_changes:identity.update(identity_changes)
        e={"statement":identity,"signature_hex":
            (identity_signer or self.issuer).sign(canonical(identity)).hex()}
        self.identity_file.write_bytes(canonical(e))
        self.identity_sha=hashbytes(self.identity_file.read_bytes())
        statement=checkpoint(self.ordinal,self.nonce,self.previous,self.proof_sha,
            self.trusted053,proof["checkpoint_sha"],proof["retained052_tip"],
            self.identity_sha,p.apin,self.recovery_pin,self.issuer_pin)
        if checkpoint_changes:statement.update(checkpoint_changes)
        record={"statement":statement,"signature_hex":
            (recovery_signer or self.recovery).sign(canonical(statement)).hex()}
        self.restart_file.write_bytes(canonical(record))
        self.restart_sha=hashbytes(self.restart_file.read_bytes())
        Server.items.update({"/identity-a":self.identity_file.read_bytes(),
            "/identity-b":self.identity_file.read_bytes(),
            "/restart-a":self.restart_file.read_bytes(),
            "/restart-b":self.restart_file.read_bytes()})
    def check(self,**overrides):
        p=self.parent
        args=dict(inputs053=self.inputs053(),archive053_path=self.db053,
            trusted_053_tip=self.trusted053,identity_path=self.identity_file,
            identity_sha=self.identity_sha,identity_nonce=self.identity_nonce,
            issuer_id="fixture_issuer_054",issuer_domain="outside_claim_054",
            issuer_pub=self.issuer_pub,issuer_pin=self.issuer_pin,
            administrator_id="fixture_admin_053",administrator_domain="authority_source_053",
            recovery_pub=self.recovery_pub,recovery_pin=self.recovery_pin,
            identity_url_a=self.base+"/identity-a",identity_host_a="127.0.0.1",
            identity_url_b=self.base+"/identity-b",identity_host_b="127.0.0.1",
            recovery_path=self.restart_file,recovery_sha=self.restart_sha,
            ordinal=self.ordinal,nonce=self.nonce,previous054=self.previous,
            recovery_url_a=self.base+"/restart-a",recovery_host_a="127.0.0.1",
            recovery_url_b=self.base+"/restart-b",recovery_host_b="127.0.0.1",
            loopback_test=True)
        args.update(overrides);return qualify(**args)
    def ledger(self):return Ledger(self.registry,self.recovery_pub,self.recovery_pin,self.issuer_pin,self.parent.apin)
    def test_001_full_053_reverification_and_restart(self):
        self.assertEqual(self.check()["status"],"RESTART_WITNESS_CHECKPOINT_MATCHED")
    def test_002_independence_and_finality_hold(self):
        p=self.check()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_003_three_distinct_keys(self):
        self.assertEqual(len({self.parent.apin,self.issuer_pin,self.recovery_pin}),3)
    def test_004_actual_database_reopen(self):
        self.assertEqual(self.check()["retained053_tip"],self.trusted053)
    def test_005_missing_053_history_denied(self):
        self.parent.check_file.unlink()
        with self.assertRaisesRegex(Hold,"053 historical restart verification failed"):self.check()
    def test_006_053_database_deleted_denied(self):
        with Ledger053(self.db053,self.parent.cpub,self.parent.cpin,self.parent.apin) as db:
            db.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"053 historical restart verification failed"):self.check()
    def test_007_wrong_trusted_053_tip_denied(self):
        with self.assertRaisesRegex(Hold,"053 historical restart verification failed"):
            self.check(trusted_053_tip="f"*64)
    def test_008_wrong_issuer_pin_denied(self):
        with self.assertRaisesRegex(Hold,"substituted trust anchor"):
            self.check(issuer_pin="f"*64)
    def test_009_wrong_recovery_pin_denied(self):
        with self.assertRaisesRegex(Hold,"substituted trust anchor"):
            self.check(recovery_pin="f"*64)
    def test_010_forged_identity_signature_denied(self):
        self.sign(identity_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature rejected"):self.check()
    def test_011_forged_restart_signature_denied(self):
        self.sign(recovery_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature rejected"):self.check()
    def test_012_substituted_administrator_identity_denied(self):
        with self.assertRaisesRegex(Hold,"administrator identity provenance mismatch"):
            self.check(administrator_id="imposter_admin_054")
    def test_013_stale_recovery_predecessor_denied(self):
        with self.assertRaisesRegex(Hold,"signed source or authority changed"):
            self.check(previous054="f"*64)
    def test_014_nonce_replay_denied(self):
        with self.assertRaisesRegex(Hold,"signed source or authority changed"):
            self.check(nonce="restart_054_nonce_000002")
    def test_015_missing_original_identity_denied(self):
        self.identity_file.unlink()
        with self.assertRaisesRegex(Hold,"pinned identity original unavailable"):self.check()
    def test_016_changed_original_restart_denied(self):
        self.restart_file.write_bytes(self.restart_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"pinned restart original unavailable"):self.check()
    def test_017_remote_identity_conflict_denied(self):
        with self.assertRaisesRegex(Hold,"original remote readback failed"):
            self.check(identity_url_b=self.base+"/missing")
    def test_018_remote_restart_conflict_denied(self):
        with self.assertRaisesRegex(Hold,"original remote readback failed"):
            self.check(recovery_url_b=self.base+"/missing")
    def test_019_first_durable_recovery(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(r["tip"])["count"],1)
    def test_020_cross_session_replay_denied(self):
        p=self.check()
        with self.ledger() as db:r=db.consume(p,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing recovery"):
                db.consume(p,r["tip"])
    def test_021_deleted_recovery_history_denied(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(r["tip"])
    def test_022_forged_retained_recovery_denied(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            value=json.loads(db.db.execute("SELECT raw FROM receipts").fetchone()[0])
            value["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET raw=?",(canonical(value),))
            with self.assertRaisesRegex(Hold,"signature rejected"):db.audit(r["tip"])
    def test_023_two_valid_recovery_successors(self):
        with self.ledger() as db:
            r=db.consume(self.check(),GENESIS)
            self.previous=r["tip"];self.ordinal=2;self.nonce="restart_054_nonce_000002"
            self.sign()
            s=db.consume(self.check(),r["tip"])
            self.assertEqual(db.audit(s["tip"])["count"],2)
    def test_024_execution_permission_escalation_denied(self):
        self.sign(checkpoint_changes={"execute":True})
        with self.assertRaisesRegex(Hold,"signed source or authority changed"):self.check()
if __name__=="__main__":unittest.main(verbosity=2)
