"""CONVERGENCE-058 synthetic highwater over authentic 057 recovery.

The production module does not sign; local fixtures generate all key material.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import test_boundaries057 as earlier
from boundaries057 import verify as verify057
from compare043 import canonical,hashbytes,digest
from checkpoint058 import Hold,statement,qualify

class Server(BaseHTTPRequestHandler):
    blob=b""
    def log_message(self,*x):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        data=type(self).blob if self.path in ("/one","/two") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)

class Checkpoint058Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        earlier.Boundary057Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Server)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        earlier.Boundary057Tests.tearDownClass()
    def setUp(self):
        self.f=earlier.Boundary057Tests("test_001_crash_before_begin")
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"checkpoint058.json"
        self.private=Ed25519PrivateKey.generate()
        self.pub=self.private.public_key().public_bytes(serialization.Encoding.Raw,
                                                        serialization.PublicFormat.Raw).hex()
        self.pin=hashbytes(bytes.fromhex(self.pub))
        self.nonce="pinned_058_nonce_000001"
        self.previous="f"*64
        self.phase="BEFORE_BEGIN"
        self.prepare()
    def boundary_args(self):
        return dict(ledger_path=self.f.ledger_file,previous_tip=self.f.previous,
            original055_args=self.f.args(),checkpoint=self.f.previous,
            nonce=self.f.fixture.nonce,phase=self.phase)
    def prepare(self,signer=None,mod=None):
        args=self.boundary_args()
        if self.phase=="AFTER_COMMIT":
            proof=self.f.fixture.check()
            args["checkpoint"]=hashbytes(canonical(proof)+self.f.previous.encode())
        result=verify057(**dict(args,loopback_test=True))
        s=statement(1,self.nonce,self.previous,self.phase,result["audit_sha"],
                    result["source055_sha"],result["expected_tip"],
                    "fixture_highwater_058",self.pin,self.f.fixture.pubpin)
        if mod:s.update(mod)
        sig=(signer or self.private).sign(canonical(s)).hex()
        obj={"statement":s,"public_key_hex":self.pub,"signature_hex":sig}
        obj["receipt_sha"]=digest(obj)
        self.path.write_bytes(canonical(obj));self.sha=hashbytes(self.path.read_bytes())
        Server.blob=self.path.read_bytes()
        self.current_args=args
    def check(self,**kw):
        args=dict(boundary_args=self.current_args,original_file=self.path,
            original_sha=self.sha,witness_id="fixture_highwater_058",
            witness_public=self.pub,witness_pin=self.pin,ordinal=1,
            nonce=self.nonce,previous=self.previous,
            remote_a=self.url+"/one",host_a="127.0.0.1",
            remote_b=self.url+"/two",host_b="127.0.0.1",loopback_test=True)
        args.update(kw)
        return qualify(**args)
    def test_001_signed_prebegin_checkpoint(self):
        self.assertEqual(self.check()["status"],"SIGNED_BOUNDARY_HIGHWATER_MATCHED")
    def test_002_postbegin(self):
        self.phase="AFTER_BEGIN";self.f.crash(self.phase);self.prepare()
        self.assertEqual(self.check()["phase"],self.phase)
    def test_003_postinsert_uncommitted(self):
        self.phase="AFTER_INSERT";self.f.crash(self.phase);self.prepare()
        self.assertEqual(self.check()["recovered_tip"],self.f.previous)
    def test_004_postcommit(self):
        self.phase="AFTER_COMMIT";self.f.crash(self.phase);self.prepare()
        self.assertNotEqual(self.check()["recovered_tip"],self.f.previous)
    def test_005_missing_signed_original(self):
        self.path.unlink()
        with self.assertRaisesRegex(Hold,"signed original missing"):self.check()
    def test_006_modified_original(self):
        self.path.write_bytes(self.path.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed original missing"):self.check()
    def test_007_forged_witness(self):
        self.prepare(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"witness signature rejected"):self.check()
    def test_008_wrong_key_pin(self):
        with self.assertRaisesRegex(Hold,"source, phase or scope changed"):
            self.check(witness_pin="e"*64)
    def test_009_wrong_nonce(self):
        with self.assertRaisesRegex(Hold,"source, phase or scope changed"):
            self.check(nonce="pinned_058_nonce_000002")
    def test_010_wrong_original_predecessor(self):
        with self.assertRaisesRegex(Hold,"source, phase or scope changed"):
            self.check(previous="e"*64)
    def test_011_missing_remote_publication(self):
        with self.assertRaisesRegex(Hold,"remote readback missing"):
            self.check(remote_b=self.url+"/missing")
    def test_012_competing_remote_publication(self):
        with self.assertRaisesRegex(Hold,"remote readback missing"):
            self.check(remote_b=self.url+"/competing")
    def test_013_duplicate_remote_source(self):
        with self.assertRaisesRegex(Hold,"duplicate publication"):
            self.check(remote_b=self.url+"/one")
    def test_014_wrong_trusted_boundary_tip(self):
        args=self.current_args.copy();args["checkpoint"]="e"*64
        with self.assertRaisesRegex(Hold,"original 057 boundary failed"):
            self.check(boundary_args=args)
    def test_015_corrupt_historical_source(self):
        self.f.fixture.original.unlink()
        with self.assertRaisesRegex(Hold,"original 057 boundary failed"):
            self.check()
    def test_016_scope_escalation(self):
        self.prepare(mod={"execute":True})
        with self.assertRaisesRegex(Hold,"source, phase or scope changed"):
            self.check()
    def test_017_finality_retains_hold(self):
        p=self.check()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
if __name__=="__main__":unittest.main(verbosity=2)
