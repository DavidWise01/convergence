"""CONVERGENCE-060: original 059 custody, second signer, rollback, replay tests.

All identities and remote sites are local synthetic fixtures. No independence
or external highwater finality may be inferred from these passing tests.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,digest,hashbytes
from monotonic059 import Ledger as Ledger059,GENESIS as GENESIS059
import test_monotonic059 as prior
from custody060 import GENESIS,Hold,statement,qualify,Ledger

class Remote(BaseHTTPRequestHandler):
    body=b""
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        payload=type(self).body if self.path in ("/one","/two") else b"conflicting"
        self.send_response(200);self.send_header("Content-Length",str(len(payload)))
        self.end_headers();self.wfile.write(payload)

class Custody060Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.Monotonic059Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Remote)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        prior.Monotonic059Tests.tearDownClass()
    def setUp(self):
        self.f=prior.Monotonic059Tests("test_001_signed_058_and_059")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.db059=root/"archive059.sqlite"
        with Ledger059(self.db059,self.f.wpub,self.f.wpin,self.f.apin) as db:
            self.tip059=db.consume(self.f.check(),GENESIS059)["tip"]
        self.private=Ed25519PrivateKey.generate()
        self.pub=self.private.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pin=hashbytes(bytes.fromhex(self.pub))
        self.original=root/"original060.json";self.db=root/"archive060.sqlite"
        self.nonce="custody_060_nonce_000001";self.previous=GENESIS;self.ordinal=1
        self.sign()
    def upstream(self):
        f=self.f
        return dict(inputs058=f.upstream(),
            enrollment_file=f.enroll_file,enrollment_sha=f.enroll_sha,
            enrollment_nonce=f.enonce,
            authority_id="fixture_admin_059",authority_domain="authority_source_059",
            authority_pub=f.apub,authority_pin=f.apin,
            witness_id="fixture_monotonic_059",witness_domain="authority_witness_059",
            witness_pub=f.wpub,witness_pin=f.wpin,
            enrollment_url_a=f.base+"/enroll-a",enrollment_host_a="127.0.0.1",
            enrollment_url_b=f.base+"/enroll-b",enrollment_host_b="127.0.0.1",
            checkpoint_file=f.check_file,checkpoint_sha=f.check_sha,
            ordinal=f.ordinal,nonce=f.nonce,previous059=f.previous,
            checkpoint_url_a=f.base+"/check-a",checkpoint_host_a="127.0.0.1",
            checkpoint_url_b=f.base+"/check-b",checkpoint_host_b="127.0.0.1")
    def sign(self,signer=None,change=None):
        p=self.f.check()
        s=statement(self.ordinal,self.nonce,self.previous,hashbytes(canonical(p)),
                    self.tip059,p["checkpoint_sha"],"fixture_external_custodian_060",
                    self.pin,p["witness_key_sha"])
        if change:s.update(change)
        sig=(signer or self.private).sign(canonical(s)).hex()
        record={"statement":s,"public_key_hex":self.pub,"signature_hex":sig}
        record["receipt_sha"]=digest(record)
        self.original.write_bytes(canonical(record));self.original_sha=hashbytes(self.original.read_bytes())
        Remote.body=self.original.read_bytes()
    def check(self,**override):
        args=dict(inputs059=self.upstream(),archive059_path=self.db059,
            trusted059_tip=self.tip059,original060_path=self.original,
            original060_sha=self.original_sha,custodian_id="fixture_external_custodian_060",
            custodian_public=self.pub,custodian_pin=self.pin,
            ordinal=self.ordinal,nonce=self.nonce,previous060=self.previous,
            url_a=self.url+"/one",host_a="127.0.0.1",
            url_b=self.url+"/two",host_b="127.0.0.1",loopback_test=True)
        args.update(override)
        return qualify(**args)
    def ledger(self):return Ledger(self.db,self.pub,self.pin)
    def test_001_full_original_059_requalified(self):
        self.assertEqual(self.check()["status"],"SECOND_CUSTODIAN_RECONCILED")
    def test_002_distinct_keys(self):
        self.assertEqual(len({self.pin,self.f.wpin,self.f.apin}),3)
    def test_003_no_finality_promotion(self):
        r=self.check()
        self.assertEqual((r["independent_custody"],r["external_finality"],r["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_004_missing_original_059_denied(self):
        self.f.check_file.unlink()
        with self.assertRaisesRegex(Hold,"059 full original"):self.check()
    def test_005_erased_retained_059_denied(self):
        with Ledger059(self.db059,self.f.wpub,self.f.wpin,self.f.apin) as db:
            db.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"059 full original"):self.check()
    def test_006_stale_059_highwater_denied(self):
        with self.assertRaisesRegex(Hold,"059 full original"):
            self.check(trusted059_tip=GENESIS059)
    def test_007_wrong_060_custodian_key(self):
        with self.assertRaisesRegex(Hold,"substituted custodian key"):
            self.check(custodian_pin="f"*64)
    def test_008_wrong_060_custodian_identity(self):
        with self.assertRaisesRegex(Hold,"original signed reconciliation substituted"):
            self.check(custodian_id="imposter_custodian_060")
    def test_009_forged_signature(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature rejected"):self.check()
    def test_010_missing_signed_060_original(self):
        self.original.unlink()
        with self.assertRaisesRegex(Hold,"signed original unavailable"):self.check()
    def test_011_altered_060_original(self):
        self.original.write_bytes(self.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed original unavailable"):self.check()
    def test_012_wrong_060_predecessor(self):
        with self.assertRaisesRegex(Hold,"original signed reconciliation substituted"):
            self.check(previous060="f"*64)
    def test_013_wrong_nonce(self):
        with self.assertRaisesRegex(Hold,"original signed reconciliation substituted"):
            self.check(nonce="custody_060_nonce_000002")
    def test_014_competing_remote_source(self):
        with self.assertRaisesRegex(Hold,"original remote readback failed"):
            self.check(url_b=self.url+"/conflicting")
    def test_015_missing_remote_source(self):
        with self.assertRaisesRegex(Hold,"original remote readback failed"):
            self.check(url_b=self.url+"/missing")
    def test_016_redirect_denied(self):
        with self.assertRaisesRegex(Hold,"original remote readback failed"):
            self.check(url_b=self.url+"/redirect")
    def test_017_duplicate_remote_source(self):
        with self.assertRaisesRegex(Hold,"duplicate remote source"):
            self.check(url_b=self.url+"/one")
    def test_018_first_retained_custody(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_019_cross_session_replay_denied(self):
        proof=self.check()
        with self.ledger() as db:first=db.consume(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing"):
                db.consume(proof,first["tip"])
    def test_020_trusted_highwater_rollback_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(GENESIS)
    def test_021_deleted_history_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(out["tip"])
    def test_022_retained_signed_original_tampering(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            p=json.loads(db.db.execute("SELECT original FROM receipts").fetchone()[0])
            p["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET original=?",(canonical(p),))
            with self.assertRaisesRegex(Hold,"signature rejected"):db.audit(out["tip"])
    def test_023_second_signed_successor(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.ordinal=2;self.previous=first["tip"];self.nonce="custody_060_nonce_000002"
            self.sign()
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_024_forbidden_execution_denied(self):
        self.sign(change={"execute":True})
        with self.assertRaisesRegex(Hold,"original signed reconciliation substituted"):self.check()
if __name__=="__main__":unittest.main(verbosity=2)
