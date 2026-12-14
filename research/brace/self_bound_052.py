"""SELF-BOUND-052: pinned provenance genesis and dual-authorized root succession.

Offline, synthetic verifier. It does NOT independently establish provenance or custody.
Run: python -W error::ResourceWarning -m unittest self_bound_052.py -v
"""
import copy
import hashlib
import json
import unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


class Refusal(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def public(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def signed(key, payload):
    return key.sign(canonical(payload)).hex()


def verify_signature(pk, payload, signature):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(signature), canonical(payload))
    except (ValueError, TypeError, AttributeError, Exception) as exc:
        raise Refusal('invalid signature or key') from exc


def genesis(root, source):
    payload = {'protocol': 'SELF-BOUND-052/genesis', 'identity': 'SELF', 'epoch': 0,
               'root': public(root), 'source_sha256': sha(source), 'tip': 'GENESIS', 'highwater': 0}
    return {'payload': payload, 'signature': signed(root, payload)}


def rotation(predecessor, successor, identity, epoch, parent_tip, highwater, challenge):
    payload = {'protocol': 'SELF-BOUND-052/rotation', 'identity': identity, 'epoch': epoch,
               'parent_tip': parent_tip, 'highwater': highwater, 'next_root': public(successor),
               'challenge': challenge}
    return {'payload': payload, 'old_signature': signed(predecessor, payload),
            'new_signature': signed(successor, payload)}


def verify_provenance(g, pinned_root, pinned_genesis_digest, source_bytes, rotations,
                      retained_challenges, external_anchor):
    """Read-only verification: never consumes challenges or mutates caller inputs."""
    if not isinstance(g, dict) or set(g) != {'payload', 'signature'}:
        raise Refusal('genesis schema')
    p = g['payload']
    if not isinstance(p, dict) or set(p) != {'protocol', 'identity', 'epoch', 'root', 'source_sha256', 'tip', 'highwater'}:
        raise Refusal('genesis payload schema')
    if p['protocol'] != 'SELF-BOUND-052/genesis' or p['identity'] != 'SELF' or p['epoch'] != 0 or p['highwater'] != 0 or p['tip'] != 'GENESIS':
        raise Refusal('genesis semantics')
    if p['root'] != pinned_root or sha(canonical(g)) != pinned_genesis_digest:
        raise Refusal('out-of-band genesis pin mismatch')
    verify_signature(pinned_root, p, g['signature'])
    if not isinstance(source_bytes, bytes) or sha(source_bytes) != p['source_sha256']:
        raise Refusal('original source mismatch')
    if not isinstance(rotations, list) or not isinstance(retained_challenges, set):
        raise Refusal('rotation inputs')
    state = {'identity': p['identity'], 'epoch': 0, 'tip': p['tip'],
             'highwater': 0, 'root': pinned_root}
    consumed = set()
    for r in rotations:
        if not isinstance(r, dict) or set(r) != {'payload', 'old_signature', 'new_signature'}:
            raise Refusal('rotation schema')
        t = r['payload']
        if not isinstance(t, dict) or set(t) != {'protocol', 'identity', 'epoch', 'parent_tip', 'highwater', 'next_root', 'challenge'}:
            raise Refusal('rotation payload schema')
        if (t['protocol'] != 'SELF-BOUND-052/rotation' or t['identity'] != state['identity']
            or type(t['epoch']) is not int or t['epoch'] != state['epoch'] + 1
            or t['parent_tip'] != state['tip'] or type(t['highwater']) is not int
            or t['highwater'] != state['highwater'] or t['next_root'] == state['root']):
            raise Refusal('stale or inconsistent authority handoff')
        nonce = t['challenge']
        if not isinstance(nonce, str) or not nonce or nonce not in retained_challenges or nonce in consumed:
            raise Refusal('challenge missing or replayed')
        verify_signature(state['root'], t, r['old_signature'])
        verify_signature(t['next_root'], t, r['new_signature'])
        consumed.add(nonce)
        state = {'identity': state['identity'], 'epoch': t['epoch'],
                 'tip': sha(canonical(r)), 'highwater': state['highwater'] + 1,
                 'root': t['next_root']}
    if not isinstance(external_anchor, dict) or set(external_anchor) != {'identity', 'epoch', 'tip', 'highwater', 'root'}:
        raise Refusal('anchor schema')
    if any(state[k] != external_anchor[k] for k in state):
        return {'decision': 'HOLD_ANCHOR', 'state': state, 'would_consume': sorted(consumed), 'external_finality': 'HOLD'}
    return {'decision': 'VERIFIED_TEST_PROVENANCE', 'state': state,
            'would_consume': sorted(consumed), 'external_finality': 'HOLD',
            'operator_independence': 'NOT ESTABLISHED'}


class Tests(unittest.TestCase):
    def setUp(self):
        self.a = Ed25519PrivateKey.generate()
        self.b = Ed25519PrivateKey.generate()
        self.c = Ed25519PrivateKey.generate()
        self.source = b'original retained bytes: SELF-052 fixture'
        self.g = genesis(self.a, self.source)
        self.pin = sha(canonical(self.g))
        self.first = rotation(self.a, self.b, 'SELF', 1, 'GENESIS', 0, 'once-1')
        self.tip1 = sha(canonical(self.first))
        self.anchor = {'identity':'SELF', 'epoch':1,'tip':self.tip1,'highwater':1,'root':public(self.b)}
    def check(self, **kw):
        return verify_provenance(kw.get('g', self.g), kw.get('pk', public(self.a)),
                                 kw.get('pin', self.pin), kw.get('source', self.source),
                                 kw.get('rotations', [self.first]),
                                 kw.get('challenges', {'once-1', 'once-2'}),
                                 kw.get('anchor', self.anchor))
    def test_valid_handoff(self):
        self.assertEqual(self.check()['decision'], 'VERIFIED_TEST_PROVENANCE')
    def test_pinned_genesis(self):
        self.assertEqual(self.check()['state']['root'], public(self.b))
    def test_wrong_bootstrap_root(self):
        with self.assertRaises(Refusal): self.check(pk=public(self.c))
    def test_wrong_out_of_band_digest(self):
        with self.assertRaises(Refusal): self.check(pin='0'*64)
    def test_modified_genesis(self):
        g=copy.deepcopy(self.g);g['payload']['identity']='OTHER'
        with self.assertRaises(Refusal): self.check(g=g)
    def test_modified_original_bytes(self):
        with self.assertRaises(Refusal): self.check(source=self.source+b'!')
    def test_forged_old_signature(self):
        r=copy.deepcopy(self.first);r['old_signature']=r['new_signature']
        with self.assertRaises(Refusal): self.check(rotations=[r])
    def test_forged_new_signature(self):
        r=copy.deepcopy(self.first);r['new_signature']='00'
        with self.assertRaises(Refusal): self.check(rotations=[r])
    def test_missing_nonce(self):
        with self.assertRaises(Refusal): self.check(challenges=set())
    def test_replay_nonce(self):
        with self.assertRaises(Refusal): self.check(rotations=[self.first, self.first])
    def test_stale_epoch(self):
        r=copy.deepcopy(self.first);r['payload']['epoch']=0
        with self.assertRaises(Refusal): self.check(rotations=[r])
    def test_stale_tip(self):
        r=copy.deepcopy(self.first);r['payload']['parent_tip']='WRONG'
        with self.assertRaises(Refusal): self.check(rotations=[r])
    def test_stale_anchor_holds(self):
        x=self.check(anchor={'identity':'SELF','epoch':0,'tip':'GENESIS','highwater':0,'root':public(self.a)})
        self.assertEqual(x['decision'], 'HOLD_ANCHOR')
    def test_two_epochs(self):
        second=rotation(self.b,self.c,'SELF',2,self.tip1,1,'once-2')
        anchor={'identity':'SELF','epoch':2,'tip':sha(canonical(second)),'highwater':2,'root':public(self.c)}
        self.assertEqual(self.check(rotations=[self.first,second],anchor=anchor)['state']['epoch'],2)
    def test_duplicate_nonce_two_epochs(self):
        second=rotation(self.b,self.c,'SELF',2,self.tip1,1,'once-1')
        with self.assertRaises(Refusal): self.check(rotations=[self.first,second])
    def test_no_mutation(self):
        r=copy.deepcopy(self.first);ch={'once-1','once-2'};anchor=copy.deepcopy(self.anchor)
        self.check(rotations=[r],challenges=ch,anchor=anchor)
        self.assertEqual(r,self.first);self.assertEqual(ch,{'once-1','once-2'});self.assertEqual(anchor,self.anchor)
    def test_wrong_anchor_schema(self):
        with self.assertRaises(Refusal): self.check(anchor={'epoch':1})
    def test_bad_successor_identity(self):
        r=copy.deepcopy(self.first);r['payload']['identity']='INTRUDER'
        with self.assertRaises(Refusal): self.check(rotations=[r])

if __name__ == '__main__':
    unittest.main()