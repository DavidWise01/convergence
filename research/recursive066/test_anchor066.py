"""CONVERGENCE-066 two synthetic original external-anchor tests.

All keys and endpoints are controlled by this test process; no claim of
external administrative independence is permitted.
"""
import tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from precommit065 import reconcile as recon065
import test_precommit065 as prior
from anchor066 import qualify,statement,Hold

class HTTP(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*a):pass
    def do_GET(self):
        b=type(self).files.get(self.path)
        if b is None:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(b)))
        self.end_headers();self.wfile.write(b)

class Anchor066Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.Precommit065Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),HTTP)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        prior.Precommit065Tests.tearDownClass()
    def setUp(self):
        self.f=prior.Precommit065Tests("test_001_no_commits_before_a")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.f.a();self.f.b()
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.nonce="external_anchor_066_nonce_000001"
        self.keys={role:Ed25519PrivateKey.generate() for role in ("A","B")}
        self.anchors={}
        self.sign()
    def sign(self,role=None,forger=None,wrong_tip=None):
        prior_proof=recon065(self.f.args(),"AFTER_B_COMMIT")
        proof_sha=hashbytes(canonical(prior_proof))
        for r in ([role] if role else ["A","B"]):
            other="B" if r=="A" else "A"
            key=self.keys[r]
            pub=key.public_key().public_bytes(serialization.Encoding.Raw,
                                               serialization.PublicFormat.Raw).hex()
            pin=hashbytes(bytes.fromhex(pub))
            peer=self.keys[other].public_key().public_bytes(serialization.Encoding.Raw,
                                               serialization.PublicFormat.Raw).hex()
            peer_pin=hashbytes(bytes.fromhex(peer))
            source=self.f.args()["source062"]["source_a" if r=="A" else "source_b"]["custodian_pin"]
            tip=prior_proof["a_tip" if r=="A" else "b_tip"]
            st=statement(r,self.nonce,proof_sha,wrong_tip or tip,pin,peer_pin,source)
            obj={"statement":st,"public_key_hex":pub,
                 "signature_hex":(forger or key).sign(canonical(st)).hex()}
            obj["receipt_sha"]=digest(obj)
            path=self.root/("anchor-"+r+".json");path.write_bytes(canonical(obj))
            sha=hashbytes(path.read_bytes())
            HTTP.files["/"+r+"1"]=path.read_bytes()
            HTTP.files["/"+r+"2"]=path.read_bytes()
            self.anchors[r]=dict(path=path,sha=sha,pub=pub,pin=pin,source_pin=source,
               urls=(self.base+"/"+r+"1","127.0.0.1",self.base+"/"+r+"2","127.0.0.1"))
    def check(self,**kwargs):
        args=dict(source064=self.f.args(),nonce=self.nonce,
                  anchor_a=self.anchors["A"],anchor_b=self.anchors["B"],
                  loopback_test=True)
        args.update(kwargs)
        return qualify(**args)
    def test_001_two_original_signed_anchors(self):
        self.assertEqual(self.check()["status"],"DUAL_SIGNED_ANCHORS_MATCHED")
    def test_002_no_independence_promotion(self):
        self.assertFalse(self.check()["independent_administration_proven"])
    def test_003_source_history_still_hold(self):
        x=self.check()
        self.assertEqual((x["independent_custody"],x["external_finality"],x["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_004_missing_b_original(self):
        self.anchors["B"]["path"].unlink()
        with self.assertRaisesRegex(Hold,"original anchor absent"):self.check()
    def test_005_tampered_a_original(self):
        p=self.anchors["A"]["path"];p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original anchor absent"):self.check()
    def test_006_forged_a_signature(self):
        self.sign("A",forger=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_007_forged_b_signature(self):
        self.sign("B",forger=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):self.check()
    def test_008_wrong_a_highwater(self):
        self.sign("A",wrong_tip="f"*64)
        with self.assertRaisesRegex(Hold,"signature invalid|original signed statement mismatch|original anchor signature invalid"):self.check()
    def test_009_substituted_anchor_pin(self):
        a=dict(self.anchors["A"],pin="f"*64)
        with self.assertRaisesRegex(Hold,"anchor key pin invalid"):
            self.check(anchor_a=a)
    def test_010_substituted_source_pin(self):
        a=dict(self.anchors["A"],source_pin="f"*64)
        with self.assertRaisesRegex(Hold,"custody key pin mismatch"):
            self.check(anchor_a=a)
    def test_011_duplicate_anchor_signer(self):
        a=dict(self.anchors["A"],pin=self.anchors["B"]["pin"])
        with self.assertRaises(Hold):self.check(anchor_a=a)
    def test_012_unavailable_original_publication(self):
        b=dict(self.anchors["B"],urls=(self.base+"/B1","127.0.0.1",
                  self.base+"/missing","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"pinned remote anchor unavailable"):
            self.check(anchor_b=b)
    def test_013_duplicate_publication(self):
        a=dict(self.anchors["A"],urls=(self.base+"/A1","127.0.0.1",
                  self.base+"/A1","127.0.0.1"))
        with self.assertRaisesRegex(Hold,"distinct publication URLs"):
            self.check(anchor_a=a)
    def test_014_missing_signed_b_consumption(self):
        with self.f.f.f.witb() as db:db.db.execute("DELETE FROM consumed")
        with self.assertRaisesRegex(Hold,"historical signed recovery failed"):self.check()
    def test_015_truncated_a_history(self):
        with self.f.f.f.wita() as db:db.db.execute("DELETE FROM consumed")
        with self.assertRaisesRegex(Hold,"historical signed recovery failed"):self.check()
    def test_016_no_reconstructed_b_original(self):
        self.f.f.f.path_b.unlink()
        with self.assertRaisesRegex(Hold,"historical signed recovery failed"):self.check()
if __name__=="__main__":unittest.main(verbosity=2)
