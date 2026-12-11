"""CONVERGENCE-063 dual signed consumption and interrupted-half recovery tests.

The witness journals are physically separate files, but both are controlled
by one test process. This is NOT independent external administration.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import test_dual062 as previous
from compare043 import canonical,hashbytes,digest
from dual062 import Ledger as Ledger062,GENESIS as GENESIS062
from consumption063 import (GENESIS_A,GENESIS_B,Hold,Witness,statement,qualify)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

class Published(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*args):pass
    def do_GET(self):
        data=type(self).files.get(self.path)
        if data is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)

class Consumption063Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        previous.Dual062Tests.setUpClass()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),Published)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.http.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join(timeout=5)
        previous.Dual062Tests.tearDownClass()
    def setUp(self):
        self.f=previous.Dual062Tests("test_001_dual_origins_match")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.archive=p/"archive062.sqlite";self.db_a=p/"journal-a.sqlite";self.db_b=p/"journal-b.sqlite"
        self.path_a=p/"signed-a.json";self.path_b=p/"signed-b.json"
        with self.f.ledger() as db:
            # This is a different file from archive, used to derive exact
            # proof/commitment and to exercise original admission.
            candidate=self.f.check()
        with Ledger062(self.archive,self.f.f.wpub,self.f.f.wpin,self.f.wpub,self.f.wpin) as db:
            self.tip062=db.consume(candidate,GENESIS062)["tip"]
        self.nonce="consumption_063_nonce_000001";self.ordinal=1
        self.prev_a=GENESIS_A;self.prev_b=GENESIS_B
        self.sign()
    def source(self):
        return dict(source_a=self.f.a(),source_b=self.f.b(),
                    ordinal=self.f.ordinal,nonce=self.f.nonce,predecessor=self.f.previous)
    def wita(self):return Witness(self.db_a,"A",self.f.f.wpub,self.f.f.wpin,self.f.wpin)
    def witb(self):return Witness(self.db_b,"B",self.f.wpub,self.f.wpin,self.f.f.wpin)
    def sign(self,forged_a=None,forged_b=None,tip_override=None):
        candidate=self.f.check()
        self.proofsha=hashbytes(canonical(candidate))
        self.docs=[]
        for role,path,priv,key,peer,previous,forged in (
            ("A",self.path_a,self.f.f.witness,self.f.f.wpin,self.f.wpin,self.prev_a,forged_a),
            ("B",self.path_b,self.f.witness,self.f.wpin,self.f.f.wpin,self.prev_b,forged_b)):
            s=statement(role,self.ordinal,self.nonce,previous,self.proofsha,
                        tip_override or self.tip062,key,peer)
            sig=(forged or priv).sign(canonical(s)).hex()
            pub=self.f.f.wpub if role=="A" else self.f.wpub
            d={"statement":s,"public_key_hex":pub,"signature_hex":sig}
            d["receipt_sha"]=digest(d)
            path.write_bytes(canonical(d))
            self.docs.append(d)
        self.sha_a=hashbytes(self.path_a.read_bytes())
        self.sha_b=hashbytes(self.path_b.read_bytes())
        Published.files.update({"/a1":self.path_a.read_bytes(),"/a2":self.path_a.read_bytes(),
                                "/b1":self.path_b.read_bytes(),"/b2":self.path_b.read_bytes()})
    def consume_both(self):
        with self.wita() as db:a=db.consume(self.docs[0],self.prev_a)
        with self.witb() as db:b=db.consume(self.docs[1],self.prev_b)
        self.tip_a=a["tip"];self.tip_b=b["tip"]
    def inputs(self):
        return dict(source062=self.source(),archive062_path=self.archive,
            trusted062_tip=self.tip062,db_a=self.db_a,db_b=self.db_b,
            trusted_a_tip=getattr(self,"tip_a",GENESIS_A),
            trusted_b_tip=getattr(self,"tip_b",GENESIS_B),
            receipt_a_path=self.path_a,receipt_a_sha=self.sha_a,
            urls_a=(self.url+"/a1","127.0.0.1",self.url+"/a2","127.0.0.1"),
            receipt_b_path=self.path_b,receipt_b_sha=self.sha_b,
            urls_b=(self.url+"/b1","127.0.0.1",self.url+"/b2","127.0.0.1"),
            ordinal=self.ordinal,nonce=self.nonce,previous_a=self.prev_a,
            previous_b=self.prev_b,loopback_test=True)
    def check(self,**change):
        p=self.inputs();p.update(change);return qualify(**p)
    def test_001_both_origins_and_retained_consumption(self):
        self.consume_both()
        self.assertEqual(self.check()["status"],"DUAL_CONSUMPTION_RECONCILED")
    def test_002_missing_b_before_consumption(self):
        with self.wita() as db:self.tip_a=db.consume(self.docs[0],GENESIS_A)["tip"]
        with self.assertRaisesRegex(Hold,"missing or mismatched dual retained consumption"):
            self.check()
    def test_003_missing_a_before_consumption(self):
        with self.witb() as db:self.tip_b=db.consume(self.docs[1],GENESIS_B)["tip"]
        with self.assertRaisesRegex(Hold,"missing or mismatched dual retained consumption"):
            self.check()
    def test_004_062_retained_history_absent(self):
        self.consume_both()
        with Ledger062(self.archive,self.f.f.wpub,self.f.f.wpin,self.f.wpub,self.f.wpin) as db:
            db.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"complete dual historical source failed"):
            self.check()
    def test_005_wrong_062_trusted_tip(self):
        self.consume_both()
        with self.assertRaisesRegex(Hold,"complete dual historical source failed"):
            self.check(trusted062_tip=GENESIS062)
    def test_006_forged_a_original(self):
        self.sign(forged_a=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signed consumption original invalid"):self.check()
    def test_007_forged_b_original(self):
        self.sign(forged_b=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signed consumption original invalid"):self.check()
    def test_008_missing_a_published(self):
        self.consume_both()
        p=self.inputs();p["urls_a"]=(self.url+"/missing","127.0.0.1",self.url+"/a2","127.0.0.1")
        with self.assertRaisesRegex(Hold,"original publication unavailable"):qualify(**p)
    def test_009_missing_b_original(self):
        self.consume_both()
        self.path_b.unlink()
        with self.assertRaisesRegex(Hold,"signed original missing or changed"):self.check()
    def test_010_changed_a_original(self):
        self.consume_both()
        self.path_a.write_bytes(self.path_a.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed original missing or changed"):self.check()
    def test_011_duplicate_publication_url(self):
        self.consume_both()
        with self.assertRaisesRegex(Hold,"two distinct original URLs"):
            self.check(urls_a=(self.url+"/a1","127.0.0.1",self.url+"/a1","127.0.0.1"))
    def test_012_replay_after_reopen(self):
        self.consume_both()
        with self.wita() as db:
            with self.assertRaisesRegex(Hold,"stale or competing one-use predecessor"):
                db.consume(self.docs[0],self.tip_a)
    def test_013_truncated_a_history(self):
        self.consume_both()
        with self.wita() as db:db.db.execute("DELETE FROM consumed")
        with self.assertRaisesRegex(Hold,"trusted witness highwater rollback"):self.check()
    def test_014_retained_b_signature_changed(self):
        self.consume_both()
        with self.witb() as db:
            row=json.loads(db.db.execute("SELECT original FROM consumed").fetchone()[0])
            row["signature_hex"]="0"*128
            db.db.execute("UPDATE consumed SET original=?",(canonical(row),))
        with self.assertRaisesRegex(Hold,"retained witness signature invalid"):self.check()
    def test_015_distinct_database_paths_required(self):
        self.consume_both()
        with self.assertRaisesRegex(Hold,"same path"):
            self.check(db_b=self.db_a)
    def test_016_second_successor_retained(self):
        self.consume_both()
        self.prev_a=self.tip_a;self.prev_b=self.tip_b
        self.ordinal=2;self.nonce="consumption_063_nonce_000002"
        self.sign()
        self.consume_both()
        self.assertEqual(self.check()["ordinal"],2)
    def test_017_no_external_finality(self):
        self.consume_both()
        r=self.check()
        self.assertEqual((r["independent_custody"],r["external_finality"],r["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
if __name__=="__main__":unittest.main(verbosity=2)
