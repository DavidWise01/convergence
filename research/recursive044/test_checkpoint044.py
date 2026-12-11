"""CONVERGENCE-044 signed checkpoint/rejection ancestry tests.

All signatures are from test-only temporary keys; no external custodian enrolled.
"""
import json,shutil,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from runner043 import produce
from compare043 import compare,canonical,digest,hashbytes
from checkpoint044 import (Hold,GENESIS,Succession,exact_checkpoint,verify,
                           authorize,pinned_comparison,verify_signature_receipt)

class Checkpoint044Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);r=Path(d.name)
        self.a=r/"a";self.b=r/"b"
        produce("python_312",self.a)
        shutil.copytree(self.a,self.b)
        m=json.loads((self.b/"manifest.json").read_bytes())
        m["environment"]="python_313"
        m["python_version"]="3.13.0" if m["python_version"].startswith("3.12") else "3.12.0"
        (self.b/"manifest.json").write_bytes(canonical(m))
        self.comparison=compare(self.a,self.b);self.file=r/"comparison.json"
        self.file.write_bytes(canonical(self.comparison));self.file_sha=hashbytes(self.file.read_bytes())
        self.db=r/"succession.sqlite";self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.pubpin=hashbytes(bytes.fromhex(self.pub))
        self.nonce="challenge_044_000001"
    def sign(self,comparison=None,nonce=None,previous=None,key=None,pub=None,pin=None):
        comparison=comparison or self.comparison
        nonce=nonce or self.nonce;previous=previous or GENESIS
        key=key or self.key;pub=pub or self.pub;pin=pin or self.pubpin
        stmt=exact_checkpoint(comparison,previous,nonce,pin)
        sig=key.sign(canonical(stmt)).hex()
        return verify(comparison,previous,nonce,pub,pin,sig)
    def test_001_exact_signed_checkpoint(self):
        receipt=self.sign()
        self.assertEqual(receipt["statement"]["disposition"],"QUALIFIED_FOR_REVIEW")
    def test_002_source_comparison_reconstructed(self):
        self.assertEqual(pinned_comparison(self.a,self.b,self.file,self.file_sha),self.comparison)
    def test_003_modified_pinned_comparison_rejected(self):
        self.file.write_bytes(self.file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"predecessor evidence invalid"):
            pinned_comparison(self.a,self.b,self.file,self.file_sha)
    def test_004_wrong_public_key_pin_rejected(self):
        with self.assertRaisesRegex(Hold,"substituted witness"):
            self.sign(pin="f"*64)
    def test_005_wrong_signing_key_rejected(self):
        wrong=Ed25519PrivateKey.generate()
        with self.assertRaisesRegex(Hold,"invalid witness signature"):
            self.sign(key=wrong)
    def test_006_competing_comparison_after_snapshot_rejected(self):
        m=json.loads((self.b/"evaluation.json").read_bytes())
        m["noncritical_gain"]=0
        m["evidence_sha"]=digest({k:v for k,v in m.items() if k!="evidence_sha"})
        payload=canonical(m);(self.b/"evaluation.json").write_bytes(payload)
        mf=json.loads((self.b/"manifest.json").read_bytes())
        mf["evaluation_sha256"]=hashbytes(payload);mf["evaluation_digest"]=m["evidence_sha"]
        (self.b/"manifest.json").write_bytes(canonical(mf))
        with self.assertRaisesRegex(Hold,"differs"):
            pinned_comparison(self.a,self.b,self.file,self.file_sha)
    def test_007_retained_signed_successor(self):
        with Succession(self.db) as store:
            result=store.append(self.sign(),GENESIS)
            self.assertEqual(store.audit(result["tip"])["count"],1)
    def test_008_restart_exact_signed_readback(self):
        with Succession(self.db) as store:result=store.append(self.sign(),GENESIS)
        with Succession(self.db) as store:
            self.assertEqual(store.audit(result["tip"])["count"],1)
    def test_009_replay_nonce_rejected(self):
        with Succession(self.db) as store:
            first=store.append(self.sign(),GENESIS)
            with self.assertRaisesRegex(Hold,"replayed signed challenge"):
                store.append(self.sign(previous=first["tip"]),first["tip"])
    def test_010_stale_expected_tip_rejected(self):
        with Succession(self.db) as store:
            store.append(self.sign(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                store.append(self.sign(nonce="challenge_044_000002"),GENESIS)
    def test_011_competing_branch_rejected(self):
        with Succession(self.db) as store:
            first=store.append(self.sign(),GENESIS)
            with self.assertRaisesRegex(Hold,"competing signed checkpoint"):
                store.append(self.sign(nonce="challenge_044_000002",previous=GENESIS),first["tip"])
    def test_012_deleted_history_detected_by_pin(self):
        with Succession(self.db) as store:
            first=store.append(self.sign(),GENESIS)
            store.db.execute("DELETE FROM receipts")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                store.audit(first["tip"])
    def test_013_altered_signature_detected(self):
        with Succession(self.db) as store:
            first=store.append(self.sign(),GENESIS)
            store.db.execute("UPDATE receipts SET original=? WHERE ordinal=1",(b"{}",))
            with self.assertRaisesRegex(Hold,"noncanonical original"):
                store.audit(first["tip"])
    def test_014_altered_commitment_rejected(self):
        with Succession(self.db) as store:
            first=store.append(self.sign(),GENESIS)
            store.db.execute("UPDATE receipts SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"commitment mismatch"):
                store.audit(first["tip"])
    def test_015_divergent_evidence_signed_rejection(self):
        comparison=dict(self.comparison)
        comparison["same_evidence"]=False;comparison["qualified"]=False
        comparison["rejection_reason"]="CROSS_ENVIRONMENT_DIVERGENCE"
        comparison["comparison_sha"]=digest({k:v for k,v in comparison.items() if k!="comparison_sha"})
        receipt=self.sign(comparison=comparison)
        self.assertEqual(receipt["statement"]["disposition"],"REJECTED_RETAINED")
        with Succession(self.db) as store:
            result=store.append(receipt,GENESIS)
            self.assertEqual(result["disposition"],"REJECTED_RETAINED")
    def test_016_rejection_cannot_be_promoted_by_editing(self):
        comparison=dict(self.comparison)
        comparison["qualified"]=False
        comparison["comparison_sha"]=digest({k:v for k,v in comparison.items() if k!="comparison_sha"})
        receipt=self.sign(comparison=comparison)
        receipt["statement"]["disposition"]="QUALIFIED_FOR_REVIEW"
        with self.assertRaisesRegex(Hold,"invalid retained witness signature"):
            verify_signature_receipt(receipt)
    def test_017_signer_receipt_never_executes(self):
        receipt=self.sign()
        self.assertEqual(receipt["statement"]["execution"],"NOT_EXECUTED")
        self.assertEqual(receipt["statement"]["deployment"],"HOLD")
    def test_018_nonce_must_be_bounded(self):
        with self.assertRaisesRegex(Hold,"invalid one-use challenge"):
            exact_checkpoint(self.comparison,GENESIS,"short",self.pubpin)
    def test_019_forged_enrollment_key_rejected(self):
        receipt=self.sign()
        receipt["public_key_hex"]=Ed25519PrivateKey.generate().public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        with self.assertRaisesRegex(Hold,"witness identity substituted"):
            verify_signature_receipt(receipt)
    def test_020_full_source_binding_authorization(self):
        signed=self.sign()
        result=authorize(self.a,self.b,self.file,self.file_sha,GENESIS,self.nonce,
                         self.pub,self.pubpin,signed["signature_hex"])
        self.assertEqual(result,signed)
if __name__=="__main__":unittest.main(verbosity=2)
