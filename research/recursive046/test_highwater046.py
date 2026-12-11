"""CONVERGENCE-046: locally simulated distinct witness keys, live loopback GETs."""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,digest,hashbytes
from highwater046 import (Hold,GENESIS,DOMAIN,statement,signed_receipt,
                          qualify,Highwater,verify_remote)

class Publisher(BaseHTTPRequestHandler):
    body=b""
    def log_message(self,*x):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        raw=type(self).body if self.path in ("/one","/two") else b"competing bytes"
        self.send_response(200);self.send_header("Content-Length",str(len(raw)))
        self.end_headers();self.wfile.write(raw)

class Highwater046Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Publisher)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);r=Path(t.name)
        self.file=r/"signed-highwater.json";self.db=r/"witness.sqlite"
        self.private=Ed25519PrivateKey.generate()
        self.pub=self.private.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pubpin=hashbytes(bytes.fromhex(self.pub))
        self.witness="external_sim_046";self.nonce="highwater_046_nonce_000001"
        self.source={"domain":"convergence.external-checkpoint-consumption/045",
            "status":"EXACT_SIGNED_REMOTE_CHECKPOINT_MATCHED",
            "signed_sha":"a"*64,"comparison_sha":"b"*64,
            "enrollment_sha":"c"*64,"witness_id":"fixture_source_045",
            "independent_finality":"HOLD","deployment":"HOLD"}
        self.previous=GENESIS;self.ordinal=1
        self.sign()
    def sign(self,key=None,source=None,nonce=None,predecessor=None,ordinal=None):
        source=source or self.source
        nonce=nonce or self.nonce
        predecessor=predecessor or self.previous
        ordinal=ordinal or self.ordinal
        stmt=statement(ordinal,nonce,predecessor,source["signed_sha"],
            source["comparison_sha"],source["enrollment_sha"],
            source["witness_id"],self.witness,self.pubpin)
        sig=(key or self.private).sign(canonical(stmt)).hex()
        self.record={"statement":stmt,"public_key_hex":self.pub,"signature_hex":sig,
            "receipt_sha":digest({"statement":stmt,"public_key_hex":self.pub,"signature_hex":sig})}
        self.file.write_bytes(canonical(self.record))
        self.sha=hashbytes(self.file.read_bytes())
        Publisher.body=self.file.read_bytes()
    def check(self,**overrides):
        args={"source_evidence":self.source,"ordinal":self.ordinal,
            "nonce":self.nonce,"predecessor":self.previous,
            "original_path":self.file,"original_sha":self.sha,
            "trusted_witness_id":self.witness,
            "trusted_pubhex":self.pub,"trusted_pubpin":self.pubpin,
            "url_a":self.base+"/one","host_a":"127.0.0.1",
            "url_b":self.base+"/two","host_b":"127.0.0.1",
            "loopback_test":True}
        args.update(overrides)
        return qualify(**args)
    def test_001_exact_signed_highwater(self):
        r=self.check()
        self.assertEqual(r["status"],"SIGNED_REMOTE_HIGHWATER_MATCHED")
        self.assertEqual(r["external_finality"],"HOLD")
    def test_002_two_actual_http_gets(self):
        self.assertEqual(self.check()["ordinal"],1)
    def test_003_source_signature_digest_binding(self):
        self.assertEqual(self.check()["source_receipt_sha"],"a"*64)
    def test_004_signed_witness_key_substitution(self):
        other=Ed25519PrivateKey.generate().public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        with self.assertRaisesRegex(Hold,"substituted witness key"):
            self.check(trusted_pubhex=other)
    def test_005_wrong_witness_fingerprint(self):
        with self.assertRaisesRegex(Hold,"identity mismatch"):
            self.check(trusted_pubpin="f"*64)
    def test_006_forged_signature_with_self_consistent_hash(self):
        self.sign(key=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.check()
    def test_007_stale_predecessor_rejected(self):
        with self.assertRaisesRegex(Hold,"wrong source or predecessor"):
            self.check(predecessor="f"*64)
    def test_008_wrong_nonce_rejected(self):
        with self.assertRaisesRegex(Hold,"wrong source or predecessor"):
            self.check(nonce="highwater_046_nonce_000002")
    def test_009_changed_source_receipt_denied(self):
        modified=dict(self.source);modified["signed_sha"]="f"*64
        with self.assertRaisesRegex(Hold,"wrong source or predecessor"):
            self.check(source_evidence=modified)
    def test_010_missing_original_denied(self):
        self.file.unlink()
        with self.assertRaisesRegex(Hold,"original highwater unavailable"):
            self.check()
    def test_011_changed_original_bytes_denied(self):
        self.file.write_bytes(self.file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original highwater unavailable"):
            self.check()
    def test_012_competing_remote_content_denied(self):
        with self.assertRaisesRegex(Hold,"remote witness publication unavailable"):
            self.check(url_b=self.base+"/different")
    def test_013_missing_remote_denied(self):
        with self.assertRaisesRegex(Hold,"remote witness publication unavailable"):
            self.check(url_b=self.base+"/missing")
    def test_014_redirect_denied(self):
        with self.assertRaisesRegex(Hold,"remote witness publication unavailable"):
            self.check(url_b=self.base+"/redirect")
    def test_015_duplicate_remote_url_denied(self):
        with self.assertRaisesRegex(Hold,"duplicate remote URL"):
            self.check(url_b=self.base+"/one")
    def test_016_initial_durable_signed_highwater(self):
        with Highwater(self.db,self.pub,self.pubpin) as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_017_restart_replay_denied(self):
        proof=self.check()
        with Highwater(self.db,self.pub,self.pubpin) as db:
            first=db.consume(proof,GENESIS)
        with Highwater(self.db,self.pub,self.pubpin) as db:
            with self.assertRaisesRegex(Hold,"stale or competing highwater"):
                db.consume(proof,first["tip"])
    def test_018_deleted_history_detected(self):
        with Highwater(self.db,self.pub,self.pubpin) as db:
            out=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM witness")
            with self.assertRaisesRegex(Hold,"highwater mismatch"):
                db.audit(out["tip"])
    def test_019_retained_signature_tamper_denied(self):
        with Highwater(self.db,self.pub,self.pubpin) as db:
            out=db.consume(self.check(),GENESIS)
            record=db.db.execute("SELECT original FROM witness").fetchone()[0]
            altered=json.loads(record)
            altered["signature_hex"]="0"*128
            db.db.execute("UPDATE witness SET original=?",(canonical(altered),))
            with self.assertRaisesRegex(Hold,"signature invalid"):
                db.audit(out["tip"])
    def test_020_two_signed_successors_with_exact_ancestry(self):
        first=self.check()
        with Highwater(self.db,self.pub,self.pubpin) as db:
            r1=db.consume(first,GENESIS)
            self.sign(nonce="highwater_046_nonce_000002",
                      predecessor=r1["tip"],ordinal=2)
            second=self.check(ordinal=2,nonce="highwater_046_nonce_000002",
                              predecessor=r1["tip"])
            r2=db.consume(second,r1["tip"])
            self.assertEqual(db.audit(r2["tip"])["count"],2)
    def test_021_false_finality_denied(self):
        proof=self.check();proof["external_finality"]="PASS"
        with Highwater(self.db,self.pub,self.pubpin) as db:
            with self.assertRaisesRegex(Hold,"false authority"):
                db.consume(proof,GENESIS)
    def test_022_self_witness_identity_denied(self):
        with self.assertRaisesRegex(Hold,"not separately enrolled"):
            statement(1,self.nonce,GENESIS,self.source["signed_sha"],
                      self.source["comparison_sha"],self.source["enrollment_sha"],
                      self.witness,self.witness,self.pubpin)
if __name__=="__main__":unittest.main(verbosity=2)
