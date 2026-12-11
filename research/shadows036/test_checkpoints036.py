"""CONVERGENCE-036: signed authority/checkpoint replay, rotation, rollback."""
import tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from keyledger035 import KeyLedger,genesis,rotation_statement,canonical,Hold
from checkpoints036 import Checkpoints,checkpoint_genesis

def fresh():
    k=Ed25519PrivateKey.generate()
    return k,k.public_key().public_bytes_raw().hex()
def signed(k,p):return k.sign(canonical(p)).hex()
class Highwater036Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.k0,self.p0=fresh();self.k1,self.p1=fresh();self.k2,self.p2=fresh()
        self.keys=KeyLedger(self.path/"keys.sqlite",self.p0)
        self.cps=Checkpoints(self.path/"checkpoints.sqlite",self.keys)
        self.addCleanup(self.keys.close);self.addCleanup(self.cps.close)
        self.g0=genesis(self.p0);self.c0=checkpoint_genesis(self.p0)
    def checkpoint(self,nonce="convergence036-challenge-00001",private=None,auth=None,tip=None):
        return self.cps.issue(nonce,private or self.k0,auth or self.g0,
                              tip or self.c0)
    def rotate(self,old,oldpub,new,newpub,epoch,tip):
        doc=rotation_statement(epoch,"convergence036-key-rotation-"+str(epoch).zfill(6),
                               oldpub,newpub,tip)
        return self.keys.rotate(doc,signed(old,doc),signed(new,doc),tip)
    def test_001_genesis_exact_pin(self):
        self.assertEqual(self.cps.audit(self.c0,self.g0)["count"],0)
    def test_002_initial_signed_highwater(self):
        a=self.checkpoint()
        self.assertEqual(self.cps.audit(a["tip"],self.g0,True)["count"],1)
    def test_003_restart_readback(self):
        a=self.checkpoint();self.cps.close()
        self.cps=Checkpoints(self.path/"checkpoints.sqlite",self.keys)
        self.assertEqual(self.cps.audit(a["tip"],self.g0,True)["count"],1)
    def test_004_consumed_nonce_denied(self):
        a=self.checkpoint()
        with self.assertRaisesRegex(Hold,"challenge replay"):
            self.checkpoint(tip=a["tip"])
    def test_005_stale_checkpoint_tip_denied(self):
        self.checkpoint()
        with self.assertRaisesRegex(Hold,"checkpoint rollback"):
            self.checkpoint(nonce="convergence036-challenge-00002")
    def test_006_stale_authority_tip_denied(self):
        r=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        with self.assertRaisesRegex(Hold,"035 highwater rollback"):
            self.checkpoint(nonce="convergence036-challenge-00002")
    def test_007_revoked_signer_denied(self):
        r=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        with self.assertRaisesRegex(Hold,"revoked epoch mismatch"):
            self.checkpoint(auth=r["tip"])
    def test_008_successor_signed_highwater(self):
        first=self.checkpoint()
        rotation=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        with self.assertRaisesRegex(Hold,"stale relative"):
            self.cps.audit(first["tip"],rotation["tip"],True)
        second=self.checkpoint("convergence036-challenge-00002",
                               self.k1,rotation["tip"],first["tip"])
        self.assertEqual(self.cps.audit(second["tip"],rotation["tip"],True)["latest_checkpoint_epoch"],1)
    def test_009_substituted_public_key_denied(self):
        first=self.checkpoint()
        original=self.cps.db.execute("SELECT payload FROM checkpoints WHERE sequence=1").fetchone()[0]
        altered=original.replace(self.p0.encode(),self.p2.encode())
        self.cps.db.execute("UPDATE checkpoints SET payload=? WHERE sequence=1",(altered,))
        with self.assertRaisesRegex(Hold,"substituted epoch"):
            self.cps.audit(first["tip"],self.g0)
    def test_010_forged_signature_denied(self):
        first=self.checkpoint()
        self.cps.db.execute("UPDATE checkpoints SET signature=? WHERE sequence=1",
                            (signed(self.k2,{"forged":"yes"}),))
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.cps.audit(first["tip"],self.g0)
    def test_011_deleted_checkpoint_history_denied(self):
        a=self.checkpoint()
        self.cps.db.execute("DELETE FROM checkpoints")
        with self.assertRaisesRegex(Hold,"checkpoint rollback"):
            self.cps.audit(a["tip"],self.g0)
    def test_012_mutated_authority_chain_denied(self):
        a=self.checkpoint()
        r=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        self.keys.db.execute("UPDATE rotations SET new_signature=?",(signed(self.k2,{"x":"y"}),))
        with self.assertRaisesRegex(Hold,"signature invalid"):
            self.cps.audit(a["tip"],r["tip"])
    def test_013_competing_successor_signer_denied(self):
        first=self.checkpoint()
        r=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        with self.assertRaisesRegex(Hold,"revoked epoch mismatch"):
            self.checkpoint("convergence036-challenge-00002",self.k2,r["tip"],first["tip"])
    def test_014_two_rotations_historical_readback(self):
        a=self.checkpoint()
        r1=self.rotate(self.k0,self.p0,self.k1,self.p1,1,self.g0)
        b=self.checkpoint("convergence036-challenge-00002",self.k1,r1["tip"],a["tip"])
        r2=self.rotate(self.k1,self.p1,self.k2,self.p2,2,r1["tip"])
        c=self.checkpoint("convergence036-challenge-00003",self.k2,r2["tip"],b["tip"])
        result=self.cps.audit(c["tip"],r2["tip"],True)
        self.assertEqual((result["count"],result["latest_checkpoint_epoch"]),(3,2))
    def test_015_forged_checkpoint_tip_denied(self):
        a=self.checkpoint()
        with self.assertRaisesRegex(Hold,"checkpoint rollback"):
            self.cps.audit("a"*64,self.g0)
    def test_016_no_checkpoint_current_epoch_holds(self):
        with self.assertRaisesRegex(Hold,"stale relative"):
            self.cps.audit(self.c0,self.g0,True)
if __name__=="__main__":unittest.main(verbosity=2)
