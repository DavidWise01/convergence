"""SELF-BOUND-048: independent-input signed checkpoint comparison after process exit.

The anchor file and test signer are local synthetic fixtures; this is NOT independent custody.
Run from this directory: python -W error::ResourceWarning -m unittest self_bound_048.py -v
"""
import copy
from contextlib import closing
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
sys.path.insert(0, str(Path(__file__).parent))
from self_bound_047 import Ledger, run_worker, canonical, digest, IntegrityError

class AnchorError(ValueError):
    pass

def public(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def certify(state, source_bytes, signing_key):
    payload = {'protocol': 'SELF-BOUND-048/1', 'state': copy.deepcopy(state),
               'original_sha256': hashlib.sha256(source_bytes).hexdigest(),
               'checkpoint_digest': digest(state)}
    return {'payload': payload, 'signature': signing_key.sign(canonical(payload).encode()).hex()}

def verify_external(state, original_bytes, certificate, trusted_pub):
    if not isinstance(certificate, dict) or set(certificate) != {'payload','signature'}:
        raise AnchorError('certificate schema')
    p = certificate['payload']
    if not isinstance(p, dict) or set(p) != {'protocol','state','original_sha256','checkpoint_digest'}:
        raise AnchorError('payload schema')
    if p['protocol'] != 'SELF-BOUND-048/1':
        raise AnchorError('wrong protocol')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(trusted_pub)).verify(
            bytes.fromhex(certificate['signature']), canonical(p).encode())
    except Exception as exc:
        raise AnchorError('invalid external signature') from exc
    if p['checkpoint_digest'] != digest(p['state']) or p['original_sha256'] != hashlib.sha256(original_bytes).hexdigest():
        raise AnchorError('source/commitment mismatch')
    if p['state'] != state:
        raise AnchorError('recovered state disagrees with pinned certificate')
    return {'decision':'SIGNED_LOCAL_ANCHOR_MATCH','highwater':state['highwater'],
            'scope':'signature + bytes + recovered state; external control unproven'}

class Qualification(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.db=Path(t.name)/'ledger.db';self.ledger=Ledger(self.db)
        self.key=Ed25519PrivateKey.generate();self.pub=public(self.key)
        self.original=b'fixture origin self 048';self.genesis=self.ledger.read()
        self.cert=certify(self.genesis,self.original,self.key)
        self.ledger.issue('n1')
    def test_valid_genesis(self):
        self.assertEqual(verify_external(self.ledger.read(),self.original,self.cert,self.pub)['highwater'],0)
    def test_json_portability(self):
        cert=json.loads(json.dumps(self.cert))
        self.assertEqual(verify_external(self.genesis,self.original,cert,self.pub)['decision'],'SIGNED_LOCAL_ANCHOR_MATCH')
    def test_substituted_key(self):
        with self.assertRaises(AnchorError):verify_external(self.genesis,self.original,self.cert,public(Ed25519PrivateKey.generate()))
    def test_changed_original_bytes(self):
        with self.assertRaises(AnchorError):verify_external(self.genesis,b'forged',self.cert,self.pub)
    def test_modified_signed_highwater(self):
        cert=copy.deepcopy(self.cert);cert['payload']['state']['highwater']=9
        with self.assertRaises(AnchorError):verify_external(self.genesis,self.original,cert,self.pub)
    def test_modified_signature(self):
        cert=copy.deepcopy(self.cert);cert['signature']='00'
        with self.assertRaises(AnchorError):verify_external(self.genesis,self.original,cert,self.pub)
    def test_before_commit_exit_retains_pinned_genesis(self):
        p=run_worker(self.db,'before_commit',self.genesis,'n1','NEXT')
        self.assertEqual(p.returncode,37)
        self.assertEqual(self.ledger.read(),self.genesis)
        self.assertEqual(verify_external(self.ledger.read(),self.original,self.cert,self.pub)['highwater'],0)
    def test_after_commit_exit_rejects_stale_anchor(self):
        p=run_worker(self.db,'after_commit',self.genesis,'n1','NEXT')
        self.assertEqual(p.returncode,38)
        self.assertEqual(self.ledger.read()['highwater'],1)
        with self.assertRaisesRegex(AnchorError,'disagrees'):
            verify_external(self.ledger.read(),self.original,self.cert,self.pub)
    def test_after_commit_new_certificate_matches(self):
        p=run_worker(self.db,'after_commit',self.genesis,'n1','NEXT')
        self.assertEqual(p.returncode,38)
        verified=certify(self.ledger.read(),self.original,self.key)
        self.assertEqual(verify_external(self.ledger.read(),self.original,verified,self.pub)['highwater'],1)
    def test_replay_after_crash(self):
        p=run_worker(self.db,'after_commit',self.genesis,'n1','NEXT')
        self.assertEqual(p.returncode,38)
        state=self.ledger.read()
        self.assertEqual(self.ledger.advance(state,'n1','SECOND')[0],'REJECT_REPLAY')
    def test_stale_anchor_holds_new_transition(self):
        self.assertEqual(self.ledger.advance(self.genesis,'n1','NEXT')[0],'ADMITTED')
        self.ledger.issue('n2')
        self.assertEqual(self.ledger.advance(self.genesis,'n2','NEXT2')[0],'HOLD_STALE')
    def test_source_byte_size_matters(self):
        with self.assertRaises(AnchorError):verify_external(self.genesis,self.original+b'\n',self.cert,self.pub)
    def test_commit_signature_matches_state_digest(self):
        self.assertEqual(self.cert['payload']['checkpoint_digest'],digest(self.genesis))
    def test_deleted_receipt_detected(self):
        self.ledger.advance(self.genesis,'n1','NEXT')
        import sqlite3
        with closing(sqlite3.connect(self.db)) as db:
            db.execute('DELETE FROM receipts WHERE highwater=1')
            db.commit()
        with self.assertRaises(IntegrityError):self.ledger.read()

if __name__=='__main__':unittest.main()