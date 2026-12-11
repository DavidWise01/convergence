"""CONVERGENCE-067 issuer certificate and cross-session highwater tests.

All four signer identities and network endpoints are local fixture inputs.
"""
import json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from issuer067 import GENESIS,Hold,statement,qualify,Ledger
import test_anchor066 as previous

def pub(k):return k.public_key().public_bytes(
    serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class Issuer067Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):previous.Anchor066Tests.setUpClass()
    @classmethod
    def tearDownClass(cls):previous.Anchor066Tests.tearDownClass()
    def setUp(self):
        self.f=previous.Anchor066Tests("test_001_two_original_signed_anchors")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"issuer067.sqlite"
        self.keys={role:Ed25519PrivateKey.generate() for role in ("A","B")}
        self.pubs={k:pub(v) for k,v in self.keys.items()}
        self.pins={k:hashbytes(bytes.fromhex(v)) for k,v in self.pubs.items()}
        self.ordinal=1;self.nonce="issuer_067_successor_000001";self.previous=GENESIS
        self.make()
    def source(self):return dict(source064=self.f.f.args(),nonce=self.f.nonce,
        anchor_a=self.f.anchors["A"],anchor_b=self.f.anchors["B"])
    def make(self,forger=None,role_changed=None):
        self.issuers={}
        for role,peer in (("A","B"),("B","A")):
            anchor=self.f.anchors[role]
            nonce="issuer_enrollment_067_nonce_"+role+"_001"
            st=statement(role_changed or role,nonce,self.pins[role],anchor["pin"],
                         anchor["sha"],self.pins[peer])
            sig=(forger if role==role_changed else self.keys[role]).sign(canonical(st)).hex() if forger and role==role_changed else self.keys[role].sign(canonical(st)).hex()
            obj={"statement":st,"public_key_hex":self.pubs[role],"signature_hex":sig}
            obj["receipt_sha"]=digest(obj)
            path=self.root/("issuer-"+role+".json");path.write_bytes(canonical(obj))
            sha=hashbytes(path.read_bytes())
            first="/issuer"+role+"1";second="/issuer"+role+"2"
            previous.HTTP.files[first]=path.read_bytes()
            previous.HTTP.files[second]=path.read_bytes()
            self.issuers[role]={"path":path,"sha":sha,"pub":self.pubs[role],
                "pin":self.pins[role],"nonce":nonce,
                "urls":(self.f.base+first,"127.0.0.1",self.f.base+second,"127.0.0.1")}
    def check(self,**change):
        inputs=dict(source066=self.source(),issuer_a=self.issuers["A"],
            issuer_b=self.issuers["B"],ordinal=self.ordinal,
            nonce=self.nonce,previous=self.previous,loopback_test=True)
        inputs.update(change)
        return qualify(**inputs)
    def ledger(self):return Ledger(self.db,self.pubs["A"],self.pins["A"],
                                   self.pubs["B"],self.pins["B"])
    def test_001_original_dual_enrollment(self):
        self.assertEqual(self.check()["status"],"DUAL_ISSUER_ENROLLMENTS_MATCHED")
    def test_002_no_independent_governance(self):
        self.assertFalse(self.check()["independent_administration_proven"])
    def test_003_custody_finality_hold(self):
        p=self.check();self.assertEqual((p["independent_custody"],p["external_finality"],
            p["deployment"]),("UNVERIFIED","HOLD","HOLD"))
    def test_004_missing_original_issuer_a(self):
        self.issuers["A"]["path"].unlink()
        with self.assertRaisesRegex(Hold,"original issuer enrollment invalid"):self.check()
    def test_005_modified_original_issuer_b(self):
        p=self.issuers["B"]["path"];p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original issuer enrollment invalid"):self.check()
    def test_006_forged_issuer_a_signature(self):
        obj=json.loads(self.issuers["A"]["path"].read_bytes())
        obj["signature_hex"]="0"*128
        obj["receipt_sha"]=digest({k:v for k,v in obj.items() if k!="receipt_sha"})
        path=self.issuers["A"]["path"];path.write_bytes(canonical(obj))
        self.issuers["A"]["sha"]=hashbytes(path.read_bytes())
        previous.HTTP.files["/issuerA1"]=path.read_bytes()
        previous.HTTP.files["/issuerA2"]=path.read_bytes()
        with self.assertRaisesRegex(Hold,"original issuer enrollment invalid"):self.check()
    def test_007_wrong_issuer_key_pin(self):
        a=dict(self.issuers["A"],pin="f"*64)
        with self.assertRaises(Hold):self.check(issuer_a=a)
    def test_008_missing_remote_issuer_b(self):
        b=dict(self.issuers["B"],urls=(self.f.base+"/issuerB1","127.0.0.1",
            self.f.base+"/missing","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"issuer publication missing"):self.check(issuer_b=b)
    def test_009_duplicate_publication(self):
        a=dict(self.issuers["A"],urls=(self.f.base+"/issuerA1","127.0.0.1",
            self.f.base+"/issuerA1","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"two distinct issuer publication"):self.check(issuer_a=a)
    def test_010_first_signed_successor_retained(self):
        with self.ledger() as db:
            state=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(state["tip"])["count"],1)
    def test_011_cross_session_replay_refused(self):
        proof=self.check()
        with self.ledger() as db:state=db.consume(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing successor"):
                db.consume(proof,state["tip"])
    def test_012_deleted_history_refused(self):
        with self.ledger() as db:
            state=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(state["tip"])
    def test_013_signed_issuer_tampering_refused(self):
        with self.ledger() as db:
            state=db.consume(self.check(),GENESIS)
            p=json.loads(db.db.execute("SELECT original FROM receipts").fetchone()[0])
            p["issuer_b_original"]["signature_hex"]="0"*128
            db.db.execute("UPDATE receipts SET original=?",(canonical(p),))
            with self.assertRaises(Hold):db.audit(state["tip"])
    def test_014_next_monotonic_successor(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.ordinal=2;self.nonce="issuer_067_successor_000002";self.previous=first["tip"]
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_015_missing_original_anchor_b(self):
        self.f.anchors["B"]["path"].unlink()
        with self.assertRaisesRegex(Hold,"original signed dual anchors failed"):self.check()
    def test_016_false_promotion_refused(self):
        p=self.check();p["external_finality"]="PASS"
        with self.ledger() as db:
            with self.assertRaises(Hold):db.consume(p,GENESIS)
if __name__=="__main__":unittest.main(verbosity=2)
