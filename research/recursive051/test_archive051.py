"""CONVERGENCE-051 signed historical archive, rejection and rollback controls.

All signatures are locally synthesized. There is no outside custodian.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from archive051 import DOMAIN,GENESIS,Hold,statement,qualify,Archive
import test_history050 as old

class ArchiveHTTP(BaseHTTPRequestHandler):
    original=b""
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/a");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        data=type(self).original if self.path in ("/a","/b") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)

class Archive051Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old.History050Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),ArchiveHTTP)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        old.History050Tests.tearDownClass()
    def setUp(self):
        self.fixture=old.History050Tests("test_001_exact_historical_readback")
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        p=Path(tmp.name);self.original=p/"witness051.json";self.archive_path=p/"archive.sqlite"
        self.private=Ed25519PrivateKey.generate()
        self.public=self.private.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pubsha=hashbytes(bytes.fromhex(self.public))
        self.nonce="history_archive_051_000001"
        self.previous=GENESIS;self.ordinal=1
        self.sign()
    def history_args(self):
        f=self.fixture;b=f.fixture.fixture
        return {"archive_path":f.db,"expected_tip":f.tip,"catalog_path":f.catalog,
                "catalog_sha":f.catalog_sha,"custodian_key_pin":f.key_sha,
                "source_admin_pin":b.admin_src_pin,"high_admin_pin":b.admin_high_pin,
                "provenance_key_pin":f.fixture.ppin}
    def sign(self,signer=None,change=None):
        audit=self.fixture.audit()
        self.full_audit=audit
        s=statement(audit["audit_sha"],audit["catalog_sha"],audit["tip"],
                    self.previous,"fixture_archive_witness_051",self.pubsha,
                    self.nonce,self.ordinal)
        if change:s.update(change)
        sig=(signer or self.private).sign(canonical(s)).hex()
        record={"statement":s,"public_key_hex":self.public,"signature_hex":sig}
        record["receipt_sha"]=digest(record)
        self.original.write_bytes(canonical(record))
        self.sha=hashbytes(self.original.read_bytes())
        ArchiveHTTP.original=self.original.read_bytes()
    def check(self,**kw):
        args={"history_args":self.history_args(),"original_path":self.original,
              "original_sha":self.sha,"expected_archive_tip":self.previous,
              "witness_id":"fixture_archive_witness_051",
              "public_hex":self.public,"pub_sha":self.pubsha,
              "ordinal":self.ordinal,"nonce":self.nonce,
              "url_a":self.url+"/a","host_a":"127.0.0.1",
              "url_b":self.url+"/b","host_b":"127.0.0.1",
              "loopback_test":True}
        args.update(kw);return qualify(**args)
    def ledger(self):return Archive(self.archive_path,self.pubsha)
    def test_001_full_original_audit_bound_to_signature(self):
        r=self.check()
        self.assertEqual(r["history050_sha"],self.full_audit["audit_sha"])
    def test_002_no_promotion(self):
        r=self.check()
        self.assertEqual((r["independent_custody"],r["external_finality"],r["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_003_live_two_endpoint_local_http(self):
        self.assertEqual(self.check()["status"],"HISTORICAL_ARCHIVE_SIGNATURE_MATCHED")
    def test_004_missing_full_source_denied(self):
        self.fixture.source.unlink()
        with self.assertRaisesRegex(Hold,"complete 050 historical originals failed"):
            self.check()
    def test_005_changed_catalog_denied(self):
        self.fixture.catalog.write_bytes(self.fixture.catalog.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"complete 050 historical originals failed"):
            self.check()
    def test_006_forged_witness_signature_denied(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"archive witness signature invalid"):
            self.check()
    def test_007_substituted_witness_identity_denied(self):
        with self.assertRaisesRegex(Hold,"competing history or predecessor"):
            self.check(witness_id="changed_archive_witness_051")
    def test_008_substituted_public_key_pin_denied(self):
        with self.assertRaisesRegex(Hold,"competing history or predecessor"):
            self.check(pub_sha="f"*64)
    def test_009_wrong_archive_predecessor_denied(self):
        with self.assertRaisesRegex(Hold,"competing history or predecessor"):
            self.check(expected_archive_tip="f"*64)
    def test_010_wrong_nonce_denied(self):
        with self.assertRaisesRegex(Hold,"competing history or predecessor"):
            self.check(nonce="history_archive_051_000002")
    def test_011_original_signed_receipt_missing(self):
        self.original.unlink()
        with self.assertRaisesRegex(Hold,"original archive unavailable"):
            self.check()
    def test_012_original_signed_bytes_changed(self):
        self.original.write_bytes(self.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original archive unavailable"):
            self.check()
    def test_013_remote_competing_bytes_refused(self):
        with self.assertRaisesRegex(Hold,"original archive publication unavailable"):
            self.check(url_b=self.url+"/competing")
    def test_014_remote_missing_refused(self):
        with self.assertRaisesRegex(Hold,"original archive publication unavailable"):
            self.check(url_b=self.url+"/missing")
    def test_015_redirect_refused(self):
        with self.assertRaisesRegex(Hold,"original archive publication unavailable"):
            self.check(url_b=self.url+"/redirect")
    def test_016_same_remote_url_refused(self):
        with self.assertRaisesRegex(Hold,"duplicate publication"):
            self.check(url_b=self.url+"/a")
    def test_017_first_retained_archive(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_018_restart_replay_refused(self):
        r=self.check()
        with self.ledger() as db:first=db.consume(r,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or conflicting archive predecessor"):
                db.consume(r,first["tip"])
    def test_019_trusted_tip_rollback_refused(self):
        with self.ledger() as db:
            result=db.consume(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(GENESIS)
    def test_020_erased_history_detected(self):
        with self.ledger() as db:
            result=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM records")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(result["tip"])
    def test_021_tampered_retained_signature_refused(self):
        with self.ledger() as db:
            result=db.consume(self.check(),GENESIS)
            rec=json.loads(db.db.execute("SELECT raw FROM records").fetchone()[0])
            rec["signature_hex"]="0"*128
            db.db.execute("UPDATE records SET raw=?",(canonical(rec),))
            with self.assertRaisesRegex(Hold,"signature invalid"):
                db.audit(result["tip"])
    def test_022_two_signed_archive_successors(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.previous=first["tip"];self.ordinal=2
            self.nonce="history_archive_051_000002";self.sign()
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_023_changed_original_historical_tip_refused(self):
        args=self.history_args();args["expected_tip"]="f"*64
        with self.assertRaisesRegex(Hold,"complete 050 historical originals failed"):
            self.check(history_args=args)
    def test_024_unapproved_execution_flag_rejected(self):
        self.sign(change={"execute":True})
        with self.assertRaisesRegex(Hold,"competing history or predecessor"):
            self.check()
if __name__=="__main__":unittest.main(verbosity=2)
