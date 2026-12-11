"""CONVERGENCE-055 simulated hard process exit and original-custody controls.

Signed originals and HTTP endpoints are fixture-controlled, not external custody.
"""
import json,os,subprocess,sys,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,hashbytes,digest
from restart054 import Ledger as Ledger054,GENESIS as GENESIS054
import test_restart054 as prior
from reconcile055 import GENESIS,Hold,statement,qualify,Ledger

class Remote(BaseHTTPRequestHandler):
    body=b""
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/one");self.end_headers();return
        if self.path=="/missing":
            self.send_response(404);self.end_headers();return
        data=type(self).body if self.path in ("/one","/two") else b"competing"
        self.send_response(200);self.send_header("Content-Length",str(len(data)))
        self.end_headers();self.wfile.write(data)

class Reconcile055Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior.Restart054Tests.setUpClass()
        cls.http=ThreadingHTTPServer(("127.0.0.1",0),Remote)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.url="http://127.0.0.1:"+str(cls.http.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown();cls.http.server_close();cls.thread.join(timeout=5)
        prior.Restart054Tests.tearDownClass()
    def setUp(self):
        self.parent=prior.Restart054Tests("test_001_full_053_reverification_and_restart")
        self.parent.setUp();self.addCleanup(self.parent.doCleanups)
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        p=Path(t.name)
        self.archive054=p/"retained054.sqlite"
        with Ledger054(self.archive054,self.parent.recovery_pub,self.parent.recovery_pin,
                       self.parent.issuer_pin,self.parent.parent.apin) as ledger:
            self.trusted054=ledger.consume(self.parent.check(),GENESIS054)["tip"]
        self.private=Ed25519PrivateKey.generate()
        self.pub=self.private.public_key().public_bytes(serialization.Encoding.Raw,
                                                        serialization.PublicFormat.Raw).hex()
        self.pubpin=hashbytes(bytes.fromhex(self.pub))
        self.original=p/"signed055.json";self.db=p/"retained055.sqlite"
        self.nonce="reconcile_055_nonce_000001";self.previous=GENESIS;self.ordinal=1
        self.sign()
    def upstream(self):
        p=self.parent
        return dict(inputs053=p.inputs053(),archive053_path=p.db053,
            trusted_053_tip=p.trusted053,identity_path=p.identity_file,
            identity_sha=p.identity_sha,identity_nonce=p.identity_nonce,
            issuer_id="fixture_issuer_054",issuer_domain="outside_claim_054",
            issuer_pub=p.issuer_pub,issuer_pin=p.issuer_pin,
            administrator_id="fixture_admin_053",administrator_domain="authority_source_053",
            recovery_pub=p.recovery_pub,recovery_pin=p.recovery_pin,
            identity_url_a=p.base+"/identity-a",identity_host_a="127.0.0.1",
            identity_url_b=p.base+"/identity-b",identity_host_b="127.0.0.1",
            recovery_path=p.restart_file,recovery_sha=p.restart_sha,
            ordinal=p.ordinal,nonce=p.nonce,previous054=p.previous,
            recovery_url_a=p.base+"/restart-a",recovery_host_a="127.0.0.1",
            recovery_url_b=p.base+"/restart-b",recovery_host_b="127.0.0.1")
    def sign(self,signer=None,changes=None):
        p=self.parent;proof=p.check()
        s=statement(self.ordinal,self.nonce,self.previous,p.restart_sha,
                    hashbytes(canonical(proof)),self.trusted054,
                    p.recovery_pin,self.pubpin,"fixture_reconciler_055")
        if changes:s.update(changes)
        sig=(signer or self.private).sign(canonical(s)).hex()
        obj={"statement":s,"public_key_hex":self.pub,"signature_hex":sig}
        obj["receipt_sha"]=digest(obj)
        self.original.write_bytes(canonical(obj))
        self.origsha=hashbytes(self.original.read_bytes())
        Remote.body=self.original.read_bytes()
    def check(self,**changes):
        p=self.parent
        kwargs=dict(inputs054=self.upstream(),archive054_path=self.archive054,
            trusted_054_tip=self.trusted054,original054_path=p.restart_file,
            original054_sha=p.restart_sha,reconciliation_path=self.original,
            reconciliation_sha=self.origsha,witness_id="fixture_reconciler_055",
            witness_public=self.pub,witness_pin=self.pubpin,
            ordinal=self.ordinal,nonce=self.nonce,expected_previous055=self.previous,
            url_a=self.url+"/one",host_a="127.0.0.1",
            url_b=self.url+"/two",host_b="127.0.0.1",loopback_test=True)
        kwargs.update(changes)
        return qualify(**kwargs)
    def ledger(self):return Ledger(self.db,self.pub,self.pubpin)
    def test_001_full_history_and_signed_reconciliation(self):
        self.assertEqual(self.check()["status"],"SIGNED_INTERRUPTION_RECOVERY_MATCHED")
    def test_002_no_independence_promotion(self):
        p=self.check()
        self.assertEqual((p["independent_custody"],p["external_finality"],p["deployment"]),
                         ("UNVERIFIED","HOLD","HOLD"))
    def test_003_original_054_recovery_deleted(self):
        self.parent.restart_file.unlink()
        with self.assertRaisesRegex(Hold,"complete 054 history"):self.check()
    def test_004_retained_054_history_erased(self):
        with Ledger054(self.archive054,self.parent.recovery_pub,self.parent.recovery_pin,
                       self.parent.issuer_pin,self.parent.parent.apin) as ledger:
            ledger.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Hold,"complete 054 history"):self.check()
    def test_005_wrong_054_trusted_tip(self):
        with self.assertRaisesRegex(Hold,"complete 054 history"):
            self.check(trusted_054_tip="f"*64)
    def test_006_substituted_original_054_bytes(self):
        self.parent.restart_file.write_bytes(self.parent.restart_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"complete 054 history"):self.check()
    def test_007_different_reconciliation_key_pin(self):
        with self.assertRaisesRegex(Hold,"substituted independent witness key pin"):
            self.check(witness_pin="f"*64)
    def test_008_forged_reconciliation_signature(self):
        self.sign(signer=Ed25519PrivateKey.generate())
        with self.assertRaisesRegex(Hold,"reconciliation signature invalid"):self.check()
    def test_009_stale_reconciliation_predecessor(self):
        with self.assertRaisesRegex(Hold,"signed recovery source or predecessor"):
            self.check(expected_previous055="f"*64)
    def test_010_mismatched_one_use_nonce(self):
        with self.assertRaisesRegex(Hold,"signed recovery source or predecessor"):
            self.check(nonce="reconcile_055_nonce_000002")
    def test_011_missing_reconciliation_original(self):
        self.original.unlink()
        with self.assertRaisesRegex(Hold,"signed reconciliation missing"):self.check()
    def test_012_changed_signed_original_bytes(self):
        self.original.write_bytes(self.original.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"signed reconciliation missing"):self.check()
    def test_013_competing_remote_original(self):
        with self.assertRaisesRegex(Hold,"published original missing"):
            self.check(url_b=self.url+"/conflict")
    def test_014_redirect_original_denied(self):
        with self.assertRaisesRegex(Hold,"published original missing"):
            self.check(url_b=self.url+"/redirect")
    def test_015_duplicate_publication_denied(self):
        with self.assertRaisesRegex(Hold,"duplicate publication"):
            self.check(url_b=self.url+"/one")
    def test_016_first_retained_reconciliation(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            self.assertEqual(db.audit(out["tip"])["count"],1)
    def test_017_cross_session_replay_denied(self):
        proof=self.check()
        with self.ledger() as db:out=db.consume(proof,GENESIS)
        with self.ledger() as db:
            with self.assertRaisesRegex(Hold,"competing or stale"):db.consume(proof,out["tip"])
    def test_018_full_history_erasure_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            db.db.execute("DELETE FROM reconciliations")
            with self.assertRaisesRegex(Hold,"highwater rollback"):db.audit(out["tip"])
    def test_019_tampered_retained_signature_denied(self):
        with self.ledger() as db:
            out=db.consume(self.check(),GENESIS)
            obj=json.loads(db.db.execute("SELECT original FROM reconciliations").fetchone()[0])
            obj["signature_hex"]="0"*128
            db.db.execute("UPDATE reconciliations SET original=?",(canonical(obj),))
            with self.assertRaisesRegex(Hold,"signature invalid"):db.audit(out["tip"])
    def test_020_two_reconciled_successors(self):
        with self.ledger() as db:
            first=db.consume(self.check(),GENESIS)
            self.previous=first["tip"];self.ordinal=2;self.nonce="reconcile_055_nonce_000002"
            self.sign()
            second=db.consume(self.check(),first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_021_unauthorized_execution_denied(self):
        self.sign(changes={"execute":True})
        with self.assertRaisesRegex(Hold,"signed recovery source or predecessor"):
            self.check()
    def test_022_hard_process_exit_after_commit_survives(self):
        proof=self.check();file=self.db.with_suffix(".proof.json")
        file.write_bytes(canonical(proof))
        script="""import json,os,sys
from reconcile055 import Ledger,GENESIS
p,proof,pub,pin=sys.argv[1:]
with Ledger(p,pub,pin) as d:
    result=d.consume(json.loads(open(proof,'rb').read()),GENESIS)
    from pathlib import Path
    Path(p+'.expected').write_text(result['tip'])
    os._exit(0)
"""
        env=dict(os.environ)
        child=subprocess.run([sys.executable,"-c",script,str(self.db),str(file),
                              self.pub,self.pubpin],env=env,timeout=25,capture_output=True,text=True)
        self.assertEqual(child.returncode,0,child.stderr)
        retained=Path(str(self.db)+".expected").read_text()
        with self.ledger() as db:
            self.assertEqual(db.audit(retained)["count"],1)
            with self.assertRaisesRegex(Hold,"competing or stale"):
                db.consume(proof,retained)
if __name__=="__main__":unittest.main(verbosity=2)
