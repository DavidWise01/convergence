"""CONVERGENCE-034 synthetic keys and exact signed receipt replay."""
import hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from certificate029 import read_bundle,certify
from checkpoint032 import initialize,admit as local_admit
from coordinator033 import submit as witness_submit
from protocol034 import SignedReceiptStore,Hold,status,context,verify,h

def proj(n,d):
    return [["0" if i==j==d else "1" if i==j else "0" for j in range(n)] for i in range(n)]

class Signed034Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);root=Path(t.name)
        self.db=root/"local.sqlite";self.cp=root/"localcp.json"
        self.wdb=root/"witness.sqlite";self.ack033=root/"ack033.json"
        self.sdb=root/"signed.sqlite";self.ack034=root/"signed.json"
        self.pub=root/"witness.pub";self.priv=root/"witness.key"
        self.src=root/"source.json";self.cert=root/"cert.json"
        src={"schema":"convergence.original-projections/1",
             "source":{"repository":"synthetic/testing","artifact":"fixture",
                       "commit":"synthetic","original_artifact_sha256":"0"*64},
             "projections":[proj(4,2),proj(4,3)]}
        b=json.dumps(src,sort_keys=True).encode();self.src.write_bytes(b);source_pin=h(b)
        rows,provenance=read_bundle(self.src,source_pin,2,4,3)
        cert=certify(rows);cert.update(source=provenance,bundle_sha256=source_pin)
        b=json.dumps(cert,sort_keys=True).encode();self.cert.write_bytes(b);cert_pin=h(b)
        initialize(self.db,self.cp)
        local_admit(self.db,self.cp,self.src,source_pin,self.cert,cert_pin,
                    "convergence034-test-challenge-0001",count=2,dimension=4,individual_rank=3)
        witness_submit(self.db,self.cp,self.wdb,self.ack033)
        key=Ed25519PrivateKey.generate()
        self.priv.write_bytes(key.private_bytes(serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,serialization.NoEncryption()))
        pub=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
        self.pub.write_bytes(pub);self.pub_pin=h(pub)
        self.script=Path(__file__).with_name("protocol034.py")
    def proc(self,action="issue",point=None,private=None,pin=None):
        args=[sys.executable,str(self.script),action,str(self.db),str(self.cp),
              str(self.wdb),str(self.sdb),str(self.ack034)]
        if action=="issue":args.extend([str(private or self.priv),str(self.pub),pin or self.pub_pin])
        else:args.extend([str(self.pub),pin or self.pub_pin])
        if point is not None:args.append(point)
        return subprocess.run(args,capture_output=True,text=True,env=os.environ.copy(),timeout=15)
    def test_001_verified_original_signed_receipt(self):
        p=self.proc();self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin),
                         "SIMULATED_SIGNED_ACK_MATCHED_CUSTODY_HOLD")
    def test_002_substituted_private_key_denied(self):
        key=Ed25519PrivateKey.generate();wrong=self.priv.with_name("wrong.key")
        wrong.write_bytes(key.private_bytes(serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,serialization.NoEncryption()))
        p=self.proc(private=wrong);self.assertEqual(p.returncode,2)
        self.assertIn("identity substitution",p.stderr)
    def test_003_wrong_public_key_pin_denied(self):
        p=self.proc(pin="f"*64);self.assertEqual(p.returncode,2)
        self.assertIn("public key mismatch",p.stderr)
    def test_004_hard_exit_after_sign_before_copy(self):
        p=self.proc(point="after_witness_sign");self.assertEqual(p.returncode,91,p.stderr)
        self.assertFalse(self.ack034.exists())
        self.assertEqual(status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin),
                         "HOLD_SIGNED_LOCAL_COPY_ABSENT")
    def test_005_reconcile_exact_original_signed_bytes(self):
        self.assertEqual(self.proc(point="after_witness_sign").returncode,91)
        with SignedReceiptStore(self.sdb) as s:
            request,ack=context(self.db,self.cp,self.wdb)
            original=s.read_exact(request,ack,self.pub,self.pub_pin)
        p=self.proc("reconcile");self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(self.ack034.read_bytes(),original)
    def test_006_exit_after_copy_fresh_readback(self):
        p=self.proc(point="after_local_copy");self.assertEqual(p.returncode,92,p.stderr)
        self.assertEqual(self.proc("status").returncode,0)
    def test_007_duplicate_signing_denied(self):
        self.assertEqual(self.proc().returncode,0)
        p=self.proc();self.assertEqual(p.returncode,2)
        self.assertIn("already consumed",p.stderr)
    def test_008_tamper_retained_signed_bytes_denied(self):
        self.assertEqual(self.proc().returncode,0)
        with SignedReceiptStore(self.sdb) as s:
            s.db.execute("UPDATE receipts SET signed_json=?",(b"altered",))
        with self.assertRaisesRegex(Hold,"substituted"):
            status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin)
    def test_009_forged_signature_with_updated_digest_denied(self):
        self.assertEqual(self.proc().returncode,0)
        with SignedReceiptStore(self.sdb) as s:
            row=s.db.execute("SELECT signed_json FROM receipts").fetchone()
            payload=json.loads(row[0]);payload["signature_hex"]="0"*128
            modified=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
            s.db.execute("UPDATE receipts SET signed_json=?,signed_sha=?",(modified,h(modified)))
        with self.assertRaisesRegex(Hold,"signature invalid"):
            status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin)
    def test_010_local_ack_substitution_denied(self):
        self.assertEqual(self.proc().returncode,0)
        self.ack034.write_bytes(self.ack034.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"local signed acknowledgment substituted"):
            status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin)
    def test_011_reconcile_without_signed_receipt_denied(self):
        p=self.proc("reconcile");self.assertEqual(p.returncode,2)
        self.assertIn("unavailable",p.stderr)
    def test_012_reconcile_replay_denied(self):
        self.assertEqual(self.proc(point="after_witness_sign").returncode,91)
        self.assertEqual(self.proc("reconcile").returncode,0)
        p=self.proc("reconcile");self.assertEqual(p.returncode,2)
        self.assertIn("already reconciled",p.stderr)
    def test_013_signed_source_binding_substitution_denied(self):
        self.assertEqual(self.proc().returncode,0)
        req,ack=context(self.db,self.cp,self.wdb)
        with SignedReceiptStore(self.sdb) as s:
            original=s.read_exact(req,ack,self.pub,self.pub_pin)
        forged=json.loads(original);forged["statement"]["request_sha"]="a"*64
        with self.assertRaisesRegex(Hold,"signed statement differs"):
            verify(forged,req,ack,self.pub,self.pub_pin)
    def test_014_deleted_original_witness_record_denied(self):
        self.assertEqual(self.proc().returncode,0)
        from witness033 import Witness
        with Witness(self.wdb) as w:w.db.execute("DELETE FROM receipts")
        with self.assertRaisesRegex(Exception,"missing or competing"):
            status(self.db,self.cp,self.wdb,self.sdb,self.ack034,self.pub,self.pub_pin)

if __name__=="__main__":unittest.main(verbosity=2)
