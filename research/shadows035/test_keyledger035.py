"""CONVERGENCE-035: signed succession and historical revocation controls.

Private keys exist only inside temporary test objects, never in repository.
"""
import hashlib,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from keyledger035 import KeyLedger,Hold,genesis,rotation_statement,canonical

def pair():
    secret=Ed25519PrivateKey.generate()
    pub=secret.public_key().public_bytes(
        serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    return secret,pub

def sign(secret,statement):
    return secret.sign(canonical(statement)).hex()

class KeySuccession035Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"authority.sqlite"
        self.a,self.apub=pair()
        self.b,self.bpub=pair()
        self.c,self.cpub=pair()
        self.ledger=KeyLedger(self.path,self.apub)
        self.addCleanup(self.ledger.close)
    def first(self,secret=None,successor=None,successor_pub=None,tip=None,
              nonce="convergence035-rotation-00000001"):
        prior=tip or genesis(self.apub)
        statement=rotation_statement(1,nonce,self.apub,
                   successor_pub or self.bpub,prior)
        olds=sign(secret or self.a,statement)
        news=sign(successor or self.b,statement)
        return statement,olds,news
    def rotate_first(self):
        stmt,olds,news=self.first()
        return self.ledger.rotate(stmt,olds,news,genesis(self.apub))
    def receipt(self,epoch,secret):
        statement={"domain":"convergence.receipt/035","epoch":epoch,
                   "source_sha256":"f"*64,"nonce":"receipt-035-fixed"}
        return statement,sign(secret,statement)
    def test_001_genesis_identity_and_tip(self):
        s=self.ledger.audit(genesis(self.apub))
        self.assertEqual((s["epoch"],s["current_public_key"]),(0,self.apub))
    def test_002_dual_signed_rotation(self):
        r=self.rotate_first()
        self.assertEqual(r["active_public_key"],self.bpub)
        self.assertEqual(self.ledger.audit(r["tip"])["epoch"],1)
    def test_003_restart_preserves_revocation(self):
        r=self.rotate_first()
        self.ledger.close();self.ledger=KeyLedger(self.path,self.apub)
        self.assertEqual(self.ledger.audit(r["tip"])["current_public_key"],self.bpub)
    def test_004_former_key_cannot_issue_new_receipt(self):
        r=self.rotate_first()
        statement,sig=self.receipt(0,self.a)
        with self.assertRaisesRegex(Hold,"revoked"):
            self.ledger.verify_receipt(0,statement,sig,r["tip"])
    def test_005_old_receipt_still_verifies_historically(self):
        r=self.rotate_first()
        stmt,sig=self.receipt(0,self.a)
        self.assertEqual(self.ledger.verify_receipt(0,stmt,sig,r["tip"],True)["status"],
                         "HISTORICAL_SIGNATURE_VALID")
    def test_006_successor_can_sign_current_receipt(self):
        r=self.rotate_first()
        stmt,sig=self.receipt(1,self.b)
        self.assertEqual(self.ledger.verify_receipt(1,stmt,sig,r["tip"])["status"],
                         "ACTIVE_SIGNATURE_VALID")
    def test_007_wrong_former_signature_denied(self):
        stmt,_,news=self.first()
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.ledger.rotate(stmt,sign(self.c,stmt),news,genesis(self.apub))
    def test_008_wrong_successor_signature_denied(self):
        stmt,olds,_=self.first()
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.ledger.rotate(stmt,olds,sign(self.c,stmt),genesis(self.apub))
    def test_009_stale_highwater_denied(self):
        self.rotate_first()
        stmt,olds,news=self.first()
        with self.assertRaisesRegex(Hold,"highwater rollback"):
            self.ledger.rotate(stmt,olds,news,genesis(self.apub))
    def test_010_competing_successor_denied(self):
        r=self.rotate_first()
        stmt=rotation_statement(2,"convergence035-rotation-00000002",
                  self.apub,self.cpub,r["tip"])
        with self.assertRaisesRegex(Hold,"stale or competing"):
            self.ledger.rotate(stmt,sign(self.a,stmt),sign(self.c,stmt),r["tip"])
    def test_011_replay_consumed_rotation_denied(self):
        r=self.rotate_first()
        stmt,olds,news=self.first()
        with self.assertRaisesRegex(Hold,"one-use challenge replay"):
            self.ledger.rotate(stmt,olds,news,r["tip"])
    def test_012_retained_signature_tamper_denied(self):
        self.rotate_first()
        self.ledger.db.execute("UPDATE rotations SET old_signature=?",(sign(self.c,{"bad":"data"}),))
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.ledger.audit()
    def test_013_history_rollback_against_pinned_tip_denied(self):
        r=self.rotate_first()
        self.ledger.db.execute("DELETE FROM rotations")
        with self.assertRaisesRegex(Hold,"highwater rollback"):
            self.ledger.audit(r["tip"])
    def test_014_genesis_identity_substitution_denied(self):
        self.rotate_first()
        self.ledger.db.execute("UPDATE enrollment SET original_public_key=?",(self.cpub,))
        with self.assertRaisesRegex(Hold,"original enrollment"):
            self.ledger.audit()
    def test_015_forged_historical_signature_denied(self):
        r=self.rotate_first()
        stmt,_=self.receipt(0,self.a)
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.ledger.verify_receipt(0,stmt,sign(self.c,stmt),r["tip"],True)
    def test_016_two_successive_rotations_preserve_history(self):
        first=self.rotate_first()
        stmt=rotation_statement(2,"convergence035-rotation-00000002",
                                self.bpub,self.cpub,first["tip"])
        second=self.ledger.rotate(stmt,sign(self.b,stmt),sign(self.c,stmt),first["tip"])
        self.assertEqual(self.ledger.audit(second["tip"])["historical_public_keys"],
                         [self.apub,self.bpub,self.cpub])
        old,sig=self.receipt(1,self.b)
        self.assertTrue(self.ledger.verify_receipt(1,old,sig,second["tip"],True))
        with self.assertRaisesRegex(Hold,"revoked"):
            self.ledger.verify_receipt(1,old,sig,second["tip"])
        current,current_sig=self.receipt(2,self.c)
        self.assertTrue(self.ledger.verify_receipt(2,current,current_sig,second["tip"]))
    def test_017_failed_rotation_does_not_consume_nonce(self):
        stmt,olds,news=self.first()
        with self.assertRaises(Hold):
            self.ledger.rotate(stmt,olds,sign(self.c,stmt),genesis(self.apub))
        self.assertEqual(self.ledger.audit(genesis(self.apub))["epoch"],0)
        self.assertEqual(self.ledger.rotate(stmt,olds,news,genesis(self.apub))["epoch"],1)
    def test_018_symlink_database_denied(self):
        path=self.path.with_name("alias.sqlite")
        path.symlink_to(self.path)
        with self.assertRaisesRegex(Hold,"symlink"):
            KeyLedger(path,self.apub)

if __name__=="__main__":unittest.main(verbosity=2)
