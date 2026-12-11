"""048 fixture qualification: real local HTTP, pinned provenance and replay.

All administrator, witness and provenance keys share one local test process.
The cryptographic test demonstrates NO independent external administration.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from highwater046 import GENESIS as HIGH_GENESIS
from test_crossadmin047 import CrossAdmin047Tests
from provenance048 import (DOMAIN,GENESIS,Hold,Archive,provenance_statement,
                           verify_provenance,verify)

def pub(key):
    return key.public_key().public_bytes(
        serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class SourceServer(BaseHTTPRequestHandler):
    original=b""
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/a");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        body=type(self).original if self.path in ("/a","/b") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(body)))
        self.end_headers();self.wfile.write(body)

class Provenance048Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),SourceServer)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.http.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join(timeout=5)
    def setUp(self):
        # Reuse the 047 synthetic fixture rather than bypassing its signature
        # verification. Every 048 admission revalidates the original 047 gate.
        self.fixture=CrossAdmin047Tests("test_001_signed_cross_admin_enrollment")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.admission_file=root/"original047.json"
        self.provenance_file=root/"original048.json"
        self.archive_file=root/"retained048.sqlite"
        self.admission=self.fixture.check()
        self.admission_file.write_bytes(canonical(self.admission))
        self.admission_sha=hashbytes(self.admission_file.read_bytes())
        SourceServer.original=self.admission_file.read_bytes()
        self.pkey=Ed25519PrivateKey.generate()
        self.ppub=pub(self.pkey);self.ppin=hashbytes(bytes.fromhex(self.ppub))
        self.nonce="provenance_048_nonce_0001"
        self.previous=GENESIS
        self.sign()
    def sign(self,signer=None):
        f=self.fixture
        stmt=provenance_statement(self.admission_sha,f.src_sha,f.high_sha,
               f.admin_src_pin,f.admin_high_pin,HIGH_GENESIS,
               self.previous,self.nonce,self.ppin)
        signature=(signer or self.pkey).sign(canonical(stmt)).hex()
        record={"statement":stmt,"public_key_hex":self.ppub,"signature_hex":signature}
        record["receipt_sha"]=digest(record)
        self.provenance_file.write_bytes(canonical(record))
        self.provenance_sha=hashbytes(self.provenance_file.read_bytes())
    def check(self,**changes):
        f=self.fixture
        args={"source_path":f.src_file,"source_sha":f.src_sha,
              "source_admin_pub":f.admin_src_pub,"source_admin_sha":f.admin_src_pin,
              "source_witness_pub":f.source_pub,
              "high_path":f.high_file,"high_sha":f.high_sha,
              "high_admin_pub":f.admin_high_pub,"high_admin_sha":f.admin_high_pin,
              "high_witness_pub":f.high_pub,"highwater_proof":f.proof,
              "highwater_predecessor":HIGH_GENESIS,
              "admission_path":self.admission_file,"admission_sha":self.admission_sha,
              "provenance_path":self.provenance_file,"provenance_sha":self.provenance_sha,
              "provenance_pub":self.ppub,"provenance_pub_sha":self.ppin,
              "expected_local_tip":self.previous,"nonce":self.nonce,
              "url_a":self.url+"/a","host_a":"127.0.0.1",
              "url_b":self.url+"/b","host_b":"127.0.0.1",
              "loopback_test":True}
        args.update(changes)
        return verify(**args)
    def ledger(self):
        f=self.fixture
        return Archive(self.archive_file,self.ppin,f.admin_src_pin,f.admin_high_pin)
    def test_001_original_three_anchor_provenance(self):
        r=self.check()
        self.assertEqual(r["status"],"PINNED_PROVENANCE_AND_ADMISSION_MATCHED")
    def test_002_finality_stays_hold(self):
        r=self.check()
        self.assertEqual(r["external_finality"],"HOLD")
        self.assertEqual(r["administrative_independence"],"UNVERIFIED")
    def test_003_provenance_anchor_substitution_denied(self):
        with self.assertRaisesRegex(Hold,"provenance trust anchor substituted"):
            self.check(provenance_pub_sha="f"*64)
    def test_004_original_admission_tamper_denied(self):
        self.admission_file.write_bytes(self.admission_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"047 admission unavailable"):
            self.check()
    def test_005_original_admin_signature_substitution_denied(self):
        f=self.fixture
        f.source_att["signature"]="0"*128
        f.source_att["attestation_sha"]=digest({
          "statement":f.source_att["statement"],
          "administrator_public_key":f.source_att["administrator_public_key"],
          "signature":f.source_att["signature"]})
        f.save_attestations()
        with self.assertRaisesRegex(Hold,"original administrator"):
            self.check(source_sha=f.src_sha)
    def test_006_forged_provenance_signature_denied(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"provenance signature invalid"):
            self.check()
    def test_007_stale_local_tip_denied(self):
        with self.assertRaisesRegex(Hold,"provenance predecessor or source mismatch"):
            self.check(expected_local_tip="f"*64)
    def test_008_stale_highwater_source_denied(self):
        with self.assertRaisesRegex(Hold,"original administrator"):
            self.check(highwater_predecessor="f"*64)
    def test_009_source_enrollment_substitution_denied(self):
        with self.assertRaisesRegex(Hold,"original administrator"):
            self.check(source_sha="f"*64)
    def test_010_competing_remote_admission_denied(self):
        with self.assertRaisesRegex(Hold,"remote admission readback unavailable"):
            self.check(url_b=self.url+"/wrong")
    def test_011_missing_remote_denied(self):
        with self.assertRaisesRegex(Hold,"remote admission readback unavailable"):
            self.check(url_b=self.url+"/missing")
    def test_012_redirect_remote_denied(self):
        with self.assertRaisesRegex(Hold,"remote admission readback unavailable"):
            self.check(url_b=self.url+"/redirect")
    def test_013_duplicate_remote_url_denied(self):
        with self.assertRaisesRegex(Hold,"duplicate remote admission"):
            self.check(url_b=self.url+"/a")
    def test_014_first_durable_admission(self):
        with self.ledger() as db:
            proof=self.check()
            out=db.append(proof,GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_015_cross_session_replay_denied(self):
        proof=self.check()
        with self.ledger() as db:out=db.append(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"stale or competing provenance"):
                db.append(proof,out["tip"])
    def test_016_deleted_history_detected(self):
        with self.ledger() as db:
            out=db.append(self.check(),GENESIS)
            db.db.execute("DELETE FROM succession")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(out["tip"])
    def test_017_corrupt_retained_commitment_denied(self):
        with self.ledger() as db:
            out=db.append(self.check(),GENESIS)
            db.db.execute("UPDATE succession SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"provenance changed"):
                db.audit(out["tip"])
    def test_018_substituted_archive_admin_denied(self):
        proof=self.check()
        proof["source_admin_key_sha"]="f"*64
        proof["receipt_sha"]=digest({k:v for k,v in proof.items() if k!="receipt_sha"})
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"substituted external trust anchors"):
                db.append(proof,GENESIS)
    def test_019_false_finality_promotion_denied(self):
        proof=self.check()
        proof["external_finality"]="PASS"
        proof["receipt_sha"]=digest({k:v for k,v in proof.items() if k!="receipt_sha"})
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"original verified provenance required"):
                db.append(proof,GENESIS)
    def test_020_two_successors(self):
        with self.ledger() as db:
            one=db.append(self.check(),GENESIS)
            self.previous=one["tip"]
            self.nonce="provenance_048_nonce_0002"
            self.sign()
            nextproof=self.check()
            two=db.append(nextproof,one["tip"])
            self.assertEqual(db.audit(two["tip"])["count"],2)
    def test_021_provenance_record_changed_denied(self):
        self.provenance_file.write_bytes(self.provenance_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed provenance unavailable"):
            self.check()
    def test_022_duplicate_admin_provenance_anchor_denied(self):
        f=self.fixture
        with self.assertRaisesRegex(Hold,"not key-distinct"):
            provenance_statement(self.admission_sha,f.src_sha,f.high_sha,
                f.admin_src_pin,f.admin_high_pin,HIGH_GENESIS,GENESIS,
                self.nonce,f.admin_src_pin)
if __name__=="__main__":unittest.main(verbosity=2)
