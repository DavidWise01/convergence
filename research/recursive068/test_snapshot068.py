"""CONVERGENCE-068 original issuer snapshot and retained highwater tests.

The tests use same-process fixture keys and two localhost publication paths;
there is no real independently administered issuer or physical custody.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from compare043 import canonical,hashbytes,digest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from issuer067 import Ledger as Ledger067,GENESIS as GENESIS067
import test_issuer067 as earlier
from snapshot068 import (GENESIS,SNAPSHOT_GENESIS_A,SNAPSHOT_GENESIS_B,
                         Hold,statement,qualify,Ledger)

class Publisher(BaseHTTPRequestHandler):
    sources={}
    def log_message(self,*a):pass
    def do_GET(self):
        raw=type(self).sources.get(self.path)
        if raw is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

class Snapshot068Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        earlier.Issuer067Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Publisher)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        earlier.Issuer067Tests.tearDownClass()
    def setUp(self):
        self.f=earlier.Issuer067Tests("test_001_original_dual_enrollment")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.archive=self.root/"original067.sqlite"
        self.ledger_path=self.root/"068.sqlite"
        with Ledger067(self.archive,self.f.pubs["A"],self.f.pins["A"],
                       self.f.pubs["B"],self.f.pins["B"]) as db:
            self.tip067=db.consume(self.f.check(),GENESIS067)["tip"]
        self.ordinal=1;self.nonce="snapshot_068_nonce_000001"
        self.previous={"A":SNAPSHOT_GENESIS_A,"B":SNAPSHOT_GENESIS_B}
        self.sign()
    def upstream(self):
        return dict(source066=self.f.source(),issuer_a=self.f.issuers["A"],
                    issuer_b=self.f.issuers["B"],ordinal=self.f.ordinal,
                    nonce=self.f.nonce,previous=self.f.previous)
    def sign(self,forged_role=None,tip_override=None):
        proof=self.f.check()
        proofsha=hashbytes(canonical(proof))
        self.snapshots={}
        for role,other in (("A","B"),("B","A")):
            s=statement(role,self.ordinal,self.nonce,proofsha,
                        tip_override or self.tip067,self.f.pins[role],
                        self.f.pins[other],self.previous[role])
            key=Ed25519PrivateKey.generate() if role==forged_role else self.f.keys[role]
            doc={"statement":s,"public_key_hex":self.f.pubs[role],
                 "signature_hex":key.sign(canonical(s)).hex()}
            doc["receipt_sha"]=digest(doc)
            path=self.root/("snapshot-"+role+".json")
            path.write_bytes(canonical(doc))
            sha=hashbytes(path.read_bytes())
            one="/snapshot"+role+"1";two="/snapshot"+role+"2"
            Publisher.sources[one]=path.read_bytes()
            Publisher.sources[two]=path.read_bytes()
            self.snapshots[role]={"path":path,"sha":sha,
                "pub":self.f.pubs[role],"pin":self.f.pins[role],
                "urls":(self.url+one,"127.0.0.1",
                        self.url+two,"127.0.0.1")}
    def check(self,**changes):
        args=dict(source067=self.upstream(),archive067_path=self.archive,
                  trusted067_tip=self.tip067,
                  snapshot_a=self.snapshots["A"],snapshot_b=self.snapshots["B"],
                  ordinal=self.ordinal,nonce=self.nonce,
                  previous_a=self.previous["A"],previous_b=self.previous["B"],
                  loopback_test=True)
        args.update(changes)
        return qualify(**args)
    def ledger(self):
        return Ledger(self.ledger_path,self.f.pubs["A"],self.f.pins["A"],
                      self.f.pubs["B"],self.f.pins["B"])
    def test_001_both_signed_issuer_snapshots(self):
        self.assertEqual(self.check()["status"],"DUAL_EXTERNAL_SNAPSHOTS_MATCHED")
    def test_002_independence_stays_unverified(self):
        x=self.check()
        self.assertEqual((x["independent_custody"],x["external_finality"],
            x["independent_administration_proven"]),("UNVERIFIED","HOLD",False))
    def test_003_missing_original_a(self):
        self.snapshots["A"]["path"].unlink()
        with self.assertRaisesRegex(Hold,"original signed snapshot unavailable"):
            self.check()
    def test_004_altered_original_b(self):
        f=self.snapshots["B"]["path"]
        f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original signed snapshot unavailable"):
            self.check()
    def test_005_forged_issuer_signature(self):
        self.sign(forged_role="A")
        with self.assertRaisesRegex(Hold,"original signed snapshot unavailable"):
            self.check()
    def test_006_stale_external_067_highwater(self):
        with self.assertRaisesRegex(Hold,"complete original 067 highwater failed"):
            self.check(trusted067_tip=GENESIS067)
    def test_007_validly_signed_competing_tip(self):
        self.sign(tip_override="f"*64)
        with self.assertRaisesRegex(Hold,"original signed snapshot unavailable"):
            self.check()
    def test_008_unavailable_remote_original(self):
        a=dict(self.snapshots["A"],urls=(self.url+"/snapshotA1","127.0.0.1",
                   self.url+"/missing","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"signed original remote readback failed"):
            self.check(snapshot_a=a)
    def test_009_duplicate_remote_original(self):
        b=dict(self.snapshots["B"],urls=(self.url+"/snapshotB1","127.0.0.1",
                   self.url+"/snapshotB1","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"two distinct original publication"):
            self.check(snapshot_b=b)
    def test_010_initial_retained_snapshot(self):
        with self.ledger() as db:
            x=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(x["tip"])["count"],1)
    def test_011_cross_session_replay_denied(self):
        p=self.check()
        with self.ledger() as db:x=db.consume(p,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing snapshot ordinal"):
                db.consume(p,x["tip"])
    def test_012_erased_snapshot_history_refused(self):
        with self.ledger() as db:
            x=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(x["tip"])
    def test_013_retained_snapshot_signature_tampering(self):
        with self.ledger() as db:
            x=db.consume(self.check(),GENESIS)
            p=json.loads(db.db.execute("SELECT original FROM receipts").fetchone()[0])
            p["snapshot_b_original"]["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET original=?",(canonical(p),))
            with self.assertRaises(Hold):db.audit(x["tip"])
    def test_014_two_monotonic_signed_snapshots(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.previous={"A":self.snapshots["A"]["sha"],
                           "B":self.snapshots["B"]["sha"]}
            self.ordinal=2;self.nonce="snapshot_068_nonce_000002"
            self.sign()
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_015_deleted_067_history_refused(self):
        with Ledger067(self.archive,self.f.pubs["A"],self.f.pins["A"],
                       self.f.pubs["B"],self.f.pins["B"]) as db:
            db.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"complete original 067 highwater failed"):
            self.check()
    def test_016_false_external_finality_refused(self):
        p=self.check();p["external_finality"]="PASS"
        with self.ledger() as db:
            with self.assertRaises(Hold):db.consume(p,GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
