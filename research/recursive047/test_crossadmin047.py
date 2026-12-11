"""CONVERGENCE-047 cross-administrator cryptographic enrollment tests.

All keys are locally generated fixtures. Distinct keys and labels are not
evidence of independent real-world organizational governance.
"""
import json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from compare043 import canonical,digest,hashbytes
from highwater046 import DOMAIN as HIGH_DOMAIN,GENESIS as HIGH_GENESIS,statement as high_statement,signed_receipt
from crossadmin047 import (DOMAIN,GENESIS,Hold,
                           enrollment_statement,attest,load_attestation,
                           qualify,Registry,validate_pair)

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

class CrossAdmin047Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name);self.path=root/"registry.sqlite"
        self.src_file=root/"source-admin.json";self.high_file=root/"high-admin.json"
        self.admin_source=Ed25519PrivateKey.generate()
        self.admin_high=Ed25519PrivateKey.generate()
        self.source=Ed25519PrivateKey.generate()
        self.high=Ed25519PrivateKey.generate()
        self.source_pub=pub(self.source);self.high_pub=pub(self.high)
        self.admin_src_pub=pub(self.admin_source);self.admin_high_pub=pub(self.admin_high)
        self.admin_src_pin=hashbytes(bytes.fromhex(self.admin_src_pub))
        self.admin_high_pin=hashbytes(bytes.fromhex(self.admin_high_pub))
        self.nonce="cross_admin_047_nonce_0001"
        self.make_attestations()
        self.make_highwater()
    def make_attestations(self):
        self.source_stmt=enrollment_statement("source","authority_source_047",
            "witness_source_047",self.source_pub,"organization_source_047",
            "source_enroll_047_nonce_0001")
        self.high_stmt=enrollment_statement("highwater","authority_highwater_047",
            "witness_highwater_047",self.high_pub,"organization_highwater_047",
            "high_enroll_047_nonce_0001")
        self.source_att=attest(self.source_stmt,self.admin_src_pub,self.admin_src_pin,
                               self.admin_source.sign(canonical(self.source_stmt)).hex())
        self.high_att=attest(self.high_stmt,self.admin_high_pub,self.admin_high_pin,
                             self.admin_high.sign(canonical(self.high_stmt)).hex())
        self.save_attestations()
    def save_attestations(self):
        self.src_file.write_bytes(canonical(self.source_att))
        self.high_file.write_bytes(canonical(self.high_att))
        self.src_sha=hashbytes(self.src_file.read_bytes())
        self.high_sha=hashbytes(self.high_file.read_bytes())
    def make_highwater(self,ordinal=1,nonce=None,previous=None):
        self.nonce=nonce or self.nonce
        previous=previous or HIGH_GENESIS
        stmt=high_statement(ordinal,self.nonce,previous,"a"*64,"b"*64,"c"*64,
                            "witness_source_047","witness_highwater_047",
                            hashbytes(bytes.fromhex(self.high_pub)))
        sig=self.high.sign(canonical(stmt)).hex()
        signed=signed_receipt(stmt,self.high_pub,sig,hashbytes(bytes.fromhex(self.high_pub)))
        self.proof={"domain":HIGH_DOMAIN,"status":"SIGNED_REMOTE_HIGHWATER_MATCHED",
            "ordinal":ordinal,"nonce":self.nonce,"predecessor":previous,
            "source_receipt_sha":"a"*64,"comparison_sha":"b"*64,
            "source_enrollment_sha":"c"*64,
            "source_witness_id":"witness_source_047",
            "highwater_witness_id":"witness_highwater_047",
            "highwater_key_sha":hashbytes(bytes.fromhex(self.high_pub)),
            "highwater_public_key":self.high_pub,"signature_hex":sig,
            "signed_receipt_sha":signed["receipt_sha"],
            "external_finality":"HOLD","deployment":"HOLD"}
    def check(self,**changes):
        args={"source_file":self.src_file,"source_sha":self.src_sha,
            "source_admin_pub":self.admin_src_pub,"source_admin_pin":self.admin_src_pin,
            "source_witness_pub":self.source_pub,
            "high_file":self.high_file,"high_sha":self.high_sha,
            "high_admin_pub":self.admin_high_pub,"high_admin_pin":self.admin_high_pin,
            "high_witness_pub":self.high_pub,"highwater_proof":self.proof,
            "expected_predecessor":HIGH_GENESIS}
        args.update(changes)
        return qualify(**args)
    def archive(self):
        return Registry(self.path,self.admin_src_pin,self.admin_high_pin,self.high_pub)
    def test_001_signed_cross_admin_enrollment(self):
        result=self.check()
        self.assertEqual(result["status"],"CROSS_ADMIN_ATTESTATIONS_VERIFIED")
        self.assertEqual(result["administrative_independence"],"UNVERIFIED")
    def test_002_no_autonomous_authority_or_finality(self):
        r=self.check()
        self.assertEqual((r["external_finality"],r["deployment"]),("HOLD","HOLD"))
    def test_003_distinct_admin_key_required(self):
        with self.assertRaisesRegex(Hold,"separation violated"):
            self.check(high_admin_pub=self.admin_src_pub)
    def test_004_distinct_administrator_identity_required(self):
        self.high_stmt["administrator"]=self.source_stmt["administrator"]
        self.high_att=attest(self.high_stmt,self.admin_high_pub,self.admin_high_pin,
                             self.admin_high.sign(canonical(self.high_stmt)).hex())
        self.save_attestations()
        with self.assertRaisesRegex(Hold,"separation violated"):
            self.check()
    def test_005_distinct_governance_labels_required(self):
        self.high_stmt["authority_domain"]=self.source_stmt["authority_domain"]
        self.high_att=attest(self.high_stmt,self.admin_high_pub,self.admin_high_pin,
                             self.admin_high.sign(canonical(self.high_stmt)).hex())
        self.save_attestations()
        with self.assertRaisesRegex(Hold,"separation violated"):
            self.check()
    def test_006_bad_admin_fingerprint_rejected(self):
        with self.assertRaisesRegex(Hold,"substituted pinned administrator"):
            self.check(source_admin_pin="f"*64)
    def test_007_admin_signature_forgery_rejected(self):
        self.source_att["signature"]="0"*128
        self.source_att["attestation_sha"]=digest({
           "statement":self.source_att["statement"],
           "administrator_public_key":self.source_att["administrator_public_key"],
           "signature":self.source_att["signature"]})
        self.save_attestations()
        with self.assertRaisesRegex(Hold,"administrator signature invalid"):
            self.check()
    def test_008_attestation_file_change_without_new_pin_rejected(self):
        self.src_file.write_bytes(self.src_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"publication unavailable"):
            self.check()
    def test_009_witness_enrollment_substitution_denied(self):
        with self.assertRaisesRegex(Hold,"witness enrollment substitution"):
            self.check(source_witness_pub=pub(Ed25519PrivateKey.generate()))
    def test_010_wrong_pinned_highwater_predecessor(self):
        with self.assertRaisesRegex(Hold,"trusted predecessor mismatch"):
            self.check(expected_predecessor="e"*64)
    def test_011_changed_signed_highwater_signature_rejected(self):
        self.proof["signature_hex"]="0"*128
        with self.assertRaisesRegex(Hold,"original signed highwater invalid"):
            self.check()
    def test_012_source_receipt_digest_substitution_denied(self):
        self.proof["source_receipt_sha"]="f"*64
        with self.assertRaisesRegex(Hold,"original signed highwater invalid"):
            self.check()
    def test_013_original_admission_retained(self):
        with self.archive() as db:
            r=db.append(self.check(),GENESIS)
            self.assertEqual(db.audit(r["tip"])["count"],1)
    def test_014_cross_session_readback(self):
        with self.archive() as db:r=db.append(self.check(),GENESIS)
        with self.archive() as db:
            self.assertEqual(db.audit(r["tip"])["count"],1)
    def test_015_replayed_nonce_denied(self):
        with self.archive() as db:
            first=db.append(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"competing or backward"):
                db.append(self.check(),first["tip"])
    def test_016_stale_retained_tip_rejected(self):
        with self.archive() as db:
            db.append(self.check(),GENESIS)
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(GENESIS)
    def test_017_deleted_database_history_detected(self):
        with self.archive() as db:
            first=db.append(self.check(),GENESIS)
            db.db.execute("DELETE FROM admissions")
            with self.assertRaisesRegex(Hold,"highwater rollback"):
                db.audit(first["tip"])
    def test_018_corrupted_retained_receipt_rejected(self):
        with self.archive() as db:
            first=db.append(self.check(),GENESIS)
            db.db.execute("UPDATE admissions SET commitment=? WHERE ordinal=1",("f"*64,))
            with self.assertRaisesRegex(Hold,"retained admission altered"):
                db.audit(first["tip"])
    def test_019_false_administrator_independence_rejected(self):
        altered=self.check();altered["administrative_independence"]="PASS"
        altered["receipt_sha"]=digest({k:v for k,v in altered.items() if k!="receipt_sha"})
        with self.archive() as db:
            with self.assertRaisesRegex(Hold,"signed admission verification required"):
                db.append(altered,GENESIS)
    def test_020_cross_admin_trust_anchor_changed_rejected(self):
        altered=self.check();altered["source_admin_key_sha"]="f"*64
        altered["receipt_sha"]=digest({k:v for k,v in altered.items() if k!="receipt_sha"})
        with self.archive() as db:
            with self.assertRaisesRegex(Hold,"administrator trust anchor substitution"):
                db.append(altered,GENESIS)
    def test_021_actual_successor_ordinal(self):
        with self.archive() as db:
            first=db.append(self.check(),GENESIS)
            self.make_highwater(ordinal=2,nonce="cross_admin_047_nonce_0002",
                                previous=first["tip"])
            successor=self.check(expected_predecessor=first["tip"])
            second=db.append(successor,first["tip"])
            self.assertEqual(db.audit(second["tip"])["count"],2)
    def test_022_conflicting_source_witness_identity(self):
        self.proof["source_witness_id"]="witness_imposter_047"
        with self.assertRaisesRegex(Hold,"source or highwater identity mismatch"):
            self.check()
if __name__=="__main__":unittest.main(verbosity=2)
