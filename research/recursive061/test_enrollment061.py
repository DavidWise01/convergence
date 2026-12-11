"""CONVERGENCE-061 regression tests with synthetic, locally held signer keys."""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from custody060 import Ledger as Ledger060,GENESIS as GENESIS060
import test_custody060 as old
from enrollment061 import Hold,enrollment,checkpoint,qualify

class Server(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*x):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/cp1");self.end_headers();return
        data=type(self).files.get(self.path)
        if data is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)

def pub(k):return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class Enrollment061Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old.Custody060Tests.setUpClass()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),Server)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.http.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join(timeout=5)
        old.Custody060Tests.tearDownClass()
    def setUp(self):
        self.parent=old.Custody060Tests("test_001_full_original_059_requalified")
        self.parent.setUp();self.addCleanup(self.parent.doCleanups)
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);r=Path(d.name)
        self.archive=r/"060.sqlite"
        with Ledger060(self.archive,self.parent.pub,self.parent.pin) as db:
            self.tip=db.consume(self.parent.check(),GENESIS060)["tip"]
        self.admin=Ed25519PrivateKey.generate();self.witness=Ed25519PrivateKey.generate()
        self.apub=pub(self.admin);self.wpub=pub(self.witness)
        self.apin=hashbytes(bytes.fromhex(self.apub));self.wpin=hashbytes(bytes.fromhex(self.wpub))
        self.enroll_file=r/"enrollment.json";self.cp_file=r/"checkpoint.json";self.competing=r/"competing.json"
        self.nonce="enrolled_checkpoint_061_nonce_000001"
        self.sign()
    def upstream(self):
        p=self.parent
        return dict(inputs059=p.upstream(),archive059_path=p.db059,
            trusted059_tip=p.tip059,original060_path=p.original,
            original060_sha=p.original_sha,custodian_id="fixture_external_custodian_060",
            custodian_public=p.pub,custodian_pin=p.pin,ordinal=p.ordinal,
            nonce=p.nonce,previous060=p.previous,
            url_a=p.url+"/one",host_a="127.0.0.1",
            url_b=p.url+"/two",host_b="127.0.0.1")
    def sign(self,admin_signer=None,custodian_signer=None,tip=None):
        proof=self.parent.check()
        e=enrollment("fixture_enroller_061","authority_enrollment_061",
           "fixture_external_witness_061","authority_witness_061",
           self.wpin,self.apin,"enrollment_061_nonce_000001")
        a={"statement":e,"public_key_hex":self.apub,
           "signature_hex":(admin_signer or self.admin).sign(canonical(e)).hex()}
        a["receipt_sha"]=digest(a)
        self.enroll_file.write_bytes(canonical(a));self.enroll_sha=hashbytes(self.enroll_file.read_bytes())
        s=checkpoint(1,self.nonce,hashbytes(canonical(proof)),tip or self.tip,
                     self.enroll_sha,self.wpin,proof["original060_sha"])
        b={"statement":s,"public_key_hex":self.wpub,
           "signature_hex":(custodian_signer or self.witness).sign(canonical(s)).hex()}
        b["receipt_sha"]=digest(b)
        self.cp_file.write_bytes(canonical(b));self.cp_sha=hashbytes(self.cp_file.read_bytes())
        Server.files.update({"/enroll1":self.enroll_file.read_bytes(),"/enroll2":self.enroll_file.read_bytes(),
                             "/cp1":self.cp_file.read_bytes(),"/cp2":self.cp_file.read_bytes()})
    def check(self,**changes):
        a=dict(inputs060=self.upstream(),archive060_path=self.archive,trusted060_tip=self.tip,
          authority_pub=self.apub,authority_pin=self.apin,
          authority_id="fixture_enroller_061",authority_domain="authority_enrollment_061",
          custodian_pub=self.wpub,custodian_pin=self.wpin,
          custodian_id="fixture_external_witness_061",custodian_domain="authority_witness_061",
          enrollment_path=self.enroll_file,enrollment_sha=self.enroll_sha,
          enrollment_nonce="enrollment_061_nonce_000001",
          enroll_url1=self.base+"/enroll1",enroll_host1="127.0.0.1",
          enroll_url2=self.base+"/enroll2",enroll_host2="127.0.0.1",
          checkpoint_path=self.cp_file,checkpoint_sha=self.cp_sha,ordinal=1,nonce=self.nonce,
          checkpoint_url1=self.base+"/cp1",checkpoint_host1="127.0.0.1",
          checkpoint_url2=self.base+"/cp2",checkpoint_host2="127.0.0.1",
          loopback_test=True)
        a.update(changes);return qualify(**a)
    def test_001_full_original_chain(self):
        self.assertEqual(self.check()["status"],"ENROLLED_HIGHWATER_RECONCILED")
    def test_002_three_distinct_keys(self):
        self.assertEqual(len({self.apin,self.wpin,self.parent.pin}),3)
    def test_003_status_hold(self):
        r=self.check();self.assertEqual((r["independent_custody"],r["external_finality"]),
                                        ("UNVERIFIED","HOLD"))
    def test_004_original_060_absent(self):
        self.parent.original.unlink()
        with self.assertRaisesRegex(Hold,"original 060 highwater failed"):self.check()
    def test_005_retained_060_rollback(self):
        with Ledger060(self.archive,self.parent.pub,self.parent.pin) as db:
            db.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"original 060 highwater failed"):self.check()
    def test_006_wrong_tip(self):
        with self.assertRaisesRegex(Hold,"original 060 highwater failed"):
            self.check(trusted060_tip="f"*64)
    def test_007_enrollment_signature_forgery(self):
        self.sign(admin_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_008_checkpoint_signature_forgery(self):
        self.sign(custodian_signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_009_enrollment_key_substitution(self):
        with self.assertRaisesRegex(Hold,"public key substituted"):
            self.check(authority_pin="f"*64)
    def test_010_witness_key_substitution(self):
        with self.assertRaisesRegex(Hold,"public key substituted"):
            self.check(custodian_pin="f"*64)
    def test_011_claimed_witness_identity(self):
        with self.assertRaisesRegex(Hold,"signed statement mismatch"):
            self.check(custodian_id="imposter_witness_061")
    def test_012_changed_checkpoint_nonce(self):
        with self.assertRaisesRegex(Hold,"signed statement mismatch"):
            self.check(nonce="enrolled_checkpoint_061_nonce_000002")
    def test_013_missing_enrollment_original(self):
        self.enroll_file.unlink()
        with self.assertRaisesRegex(Hold,"pinned original missing"):self.check()
    def test_014_missing_checkpoint_original(self):
        self.cp_file.unlink()
        with self.assertRaisesRegex(Hold,"pinned original missing"):self.check()
    def test_015_altered_checkpoint_original(self):
        self.cp_file.write_bytes(self.cp_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"pinned original missing"):self.check()
    def test_016_publication_conflict(self):
        with self.assertRaisesRegex(Hold,"original publication missing"):
            self.check(checkpoint_url2=self.base+"/missing")
    def test_017_duplicate_publication(self):
        with self.assertRaisesRegex(Hold,"duplicate publication"):
            self.check(checkpoint_url2=self.base+"/cp1")
    def test_018_same_exact_competing_readback_allowed(self):
        self.competing.write_bytes(self.cp_file.read_bytes())
        self.assertEqual(self.check(competing_path=self.competing,competing_sha=self.cp_sha)["status"],
                         "ENROLLED_HIGHWATER_RECONCILED")
    def test_019_competing_signed_tip_refused(self):
        proof=self.parent.check()
        s=checkpoint(1,self.nonce,hashbytes(canonical(proof)),"f"*64,
                     self.enroll_sha,self.wpin,proof["original060_sha"])
        b={"statement":s,"public_key_hex":self.wpub,"signature_hex":self.witness.sign(canonical(s)).hex()}
        b["receipt_sha"]=digest(b)
        self.competing.write_bytes(canonical(b))
        with self.assertRaisesRegex(Hold,"competing checkpoint fork"):
            self.check(competing_path=self.competing,competing_sha=hashbytes(self.competing.read_bytes()))
    def test_020_incomplete_competing_evidence(self):
        with self.assertRaisesRegex(Hold,"incomplete competing branch"):
            self.check(competing_path=self.competing)
if __name__=="__main__":unittest.main(verbosity=2)
