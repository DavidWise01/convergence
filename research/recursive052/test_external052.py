"""CONVERGENCE-052: verified 051 history, signed additional highwater tests.

Local synthetic Ed25519 keys and loopback HTTP are not independent custody.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import test_archive051 as old
from archive051 import Archive as Archive051,GENESIS as GENESIS051
from compare043 import canonical,digest,hashbytes
from external052 import (DOMAIN,GENESIS,Hold,statement,authenticate,qualify,Ledger)

class Remote(BaseHTTPRequestHandler):
    body=b""
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        b=type(self).body if self.path in ("/one","/two") else b"tampered bytes"
        self.send_response(200);self.send_header("Content-Length",str(len(b)))
        self.end_headers();self.wfile.write(b)

class Highwater052Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old.Archive051Tests.setUpClass()
        cls.remote=ThreadingHTTPServer(("127.0.0.1",0),Remote)
        cls.thread=threading.Thread(target=cls.remote.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.remote.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.remote.shutdown();cls.remote.server_close();cls.thread.join(timeout=5)
        old.Archive051Tests.tearDownClass()
    def setUp(self):
        self.fixture=old.Archive051Tests("test_001_full_original_audit_bound_to_signature")
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);r=Path(t.name)
        self.archive051_db=r/"witness051.sqlite"
        proof051=self.fixture.check()
        with Archive051(self.archive051_db,self.fixture.pubsha) as db:
            self.trusted051=db.consume(proof051,GENESIS051)["tip"]
        self.external=Ed25519PrivateKey.generate()
        self.pub=self.external.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pubsha=hashbytes(bytes.fromhex(self.pub))
        self.original=r/"external052.json";self.local=r/"external052.sqlite"
        self.nonce="separate_052_witness_000001";self.ordinal=1;self.previous=GENESIS
        self.sign()
    def upstream(self):
        f=self.fixture
        return {"history_args":f.history_args(),"original_path":f.original,
                "original_sha":f.sha,"expected_archive_tip":f.previous,
                "witness_id":"fixture_archive_witness_051",
                "public_hex":f.public,"pub_sha":f.pubsha,
                "ordinal":f.ordinal,"nonce":f.nonce,
                "url_a":f.url+"/a","host_a":"127.0.0.1",
                "url_b":f.url+"/b","host_b":"127.0.0.1"}
    def sign(self,signer=None,statement_changes=None):
        f=self.fixture
        p=f.check()
        s=statement(self.ordinal,self.nonce,self.previous,self.trusted051,
            p["archive_receipt_sha"],p["history050_sha"],
            p["catalog_sha"],p["historical049_tip"],
            "fixture_external_custodian_052",self.pubsha,f.pubsha)
        if statement_changes:s.update(statement_changes)
        signature=(signer or self.external).sign(canonical(s)).hex()
        obj={"statement":s,"public_key_hex":self.pub,"signature_hex":signature}
        obj["receipt_sha"]=digest(obj)
        self.original.write_bytes(canonical(obj))
        self.original_sha=hashbytes(self.original.read_bytes())
        Remote.body=self.original.read_bytes()
    def check(self,**kwargs):
        args=dict(archive051_args=self.upstream(),archive051_db=self.archive051_db,
            trusted_051_tip=self.trusted051,
            external_original=self.original,external_original_sha=self.original_sha,
            external_witness_id="fixture_external_custodian_052",
            external_pub=self.pub,external_pub_sha=self.pubsha,
            ordinal=self.ordinal,nonce=self.nonce,
            expected_052_previous=self.previous,
            url_a=self.url+"/one",host_a="127.0.0.1",
            url_b=self.url+"/two",host_b="127.0.0.1",
            loopback_test=True)
        args.update(kwargs)
        return qualify(**args)
    def ledger(self):return Ledger(self.local,self.pub,self.pubsha)
    def test_001_signed_reproduced_history(self):
        x=self.check()
        self.assertEqual(x["status"],"SIGNED_EXTERNAL_HIGHWATER_MATCHED")
    def test_002_no_independence_promotion(self):
        x=self.check()
        self.assertEqual((x["independent_custody"],x["external_finality"],x["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_003_distinct_witness_key(self):
        self.assertNotEqual(self.pubsha,self.fixture.pubsha)
    def test_004_matching_original_remote_readbacks(self):
        self.assertEqual(self.check()["external_original_sha"],self.original_sha)
    def test_005_modified_050_original_denied(self):
        self.fixture.fixture.source.unlink()
        with self.assertRaisesRegex(Hold,"complete 051 history"):
            self.check()
    def test_006_missing_051_original_denied(self):
        self.fixture.original.unlink()
        with self.assertRaisesRegex(Hold,"complete 051 history"):
            self.check()
    def test_007_051_archive_rollback_denied(self):
        with Archive051(self.archive051_db,self.fixture.pubsha) as db:
            db.db.execute("DELETE FROM records")
        with self.assertRaisesRegex(Hold,"complete 051 history"):
            self.check()
    def test_008_wrong_trusted_051_tip_denied(self):
        with self.assertRaisesRegex(Hold,"complete 051 history"):
            self.check(trusted_051_tip="f"*64)
    def test_009_missing_signed_original_denied(self):
        self.original.unlink()
        with self.assertRaisesRegex(Hold,"original external highwater missing"):
            self.check()
    def test_010_changed_signed_original_denied(self):
        self.original.write_bytes(self.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original external highwater missing"):
            self.check()
    def test_011_forged_external_signature_denied(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"custodian signature invalid"):
            self.check()
    def test_012_wrong_external_public_key_pin_denied(self):
        with self.assertRaisesRegex(Hold,"substituted pinned custodian"):
            self.check(external_pub_sha="f"*64)
    def test_013_stale_052_predecessor_denied(self):
        with self.assertRaisesRegex(Hold,"signed predecessor"):
            self.check(expected_052_previous="f"*64)
    def test_014_changed_nonce_denied(self):
        with self.assertRaisesRegex(Hold,"signed predecessor"):
            self.check(nonce="separate_052_witness_000002")
    def test_015_competing_publication_denied(self):
        with self.assertRaisesRegex(Hold,"external publication missing"):
            self.check(url_b=self.url+"/changed")
    def test_016_missing_publication_denied(self):
        with self.assertRaisesRegex(Hold,"external publication missing"):
            self.check(url_b=self.url+"/missing")
    def test_017_redirect_publication_denied(self):
        with self.assertRaisesRegex(Hold,"external publication missing"):
            self.check(url_b=self.url+"/redirect")
    def test_018_duplicate_url_denied(self):
        with self.assertRaisesRegex(Hold,"duplicate original-source"):
            self.check(url_b=self.url+"/one")
    def test_019_initial_retained_highwater(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_020_cross_session_nonce_replay_denied(self):
        proof=self.check()
        with self.ledger() as db:out=db.consume(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing successor"):
                db.consume(proof,out["tip"])
    def test_021_deleted_history_against_tip_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM succession")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(out["tip"])
    def test_022_retained_signature_corruption_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            p=json.loads(db.db.execute("SELECT original FROM succession").fetchone()[0])
            p["signature_hex"]="0"*128
            db.db.execute("UPDATE succession SET original=?",(canonical(p),))
            with self.assertRaisesRegex(Hold,"custodian signature invalid"):
                db.audit(out["tip"])
    def test_023_two_valid_external_successors(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.previous=out["tip"];self.ordinal=2
            self.nonce="separate_052_witness_000002";self.sign()
            two=db.consume(self.check(),out["tip"])
            self.assertEqual(db.audit(two["tip"])["count"],2)
    def test_024_unauthorized_execution_denied(self):
        self.sign(statement_changes={"execute":True})
        with self.assertRaisesRegex(Hold,"signed predecessor"):
            self.check()
if __name__=="__main__":unittest.main(verbosity=2)
