"""SELF-BOUND-055: local signed witness succession with retained SQLite highwater.

Test fixture only. A key's cryptographic validity does not establish independent custody.
Run: python -W error::ResourceWarning -m unittest self_bound_055.py -v
"""
import copy
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization


class Refusal(ValueError):
    pass


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def signature(key, obj):
    return key.sign(canonical(obj)).hex()


def verify(key_hex, obj, sig_hex):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex)).verify(
            bytes.fromhex(sig_hex), canonical(obj))
    except (ValueError, TypeError, AttributeError, Exception) as exc:
        raise Refusal('invalid signature') from exc


def genesis(root, source_digest):
    p = {'protocol': 'SELF-BOUND-055/genesis-v1', 'identity': 'SELF',
         'epoch': 0, 'highwater': 0, 'tip': 'GENESIS',
         'key': pub(root), 'source_digest': source_digest}
    return {'payload': p, 'signature': signature(root, p)}


def transition(old_key, new_key, state, nonce, highwater=None, tip=None):
    p = {'protocol': 'SELF-BOUND-055/succession-v1',
         'identity': state['identity'], 'parent_tip': state['tip'],
         'parent_highwater': state['highwater'], 'parent_epoch': state['epoch'],
         'new_epoch': state['epoch'] + 1,
         'new_highwater': state['highwater'] if highwater is None else highwater,
         'new_tip': state['tip'] if tip is None else tip,
         'next_key': pub(new_key), 'nonce': nonce,
         'source_digest': state['source_digest']}
    return {'payload': p, 'predecessor_signature': signature(old_key, p),
            'successor_signature': signature(new_key, p)}


def _state_from_genesis(record, root_pin, genesis_pin):
    if not isinstance(record, dict) or set(record) != {'payload', 'signature'}:
        raise Refusal('genesis record shape')
    p = record['payload']
    if not isinstance(p, dict) or set(p) != {'protocol', 'identity', 'epoch', 'highwater', 'tip', 'key', 'source_digest'}:
        raise Refusal('genesis payload shape')
    if (p['protocol'] != 'SELF-BOUND-055/genesis-v1' or p['identity'] != 'SELF'
        or type(p['epoch']) is not int or p['epoch'] != 0
        or type(p['highwater']) is not int or p['highwater'] != 0
        or p['tip'] != 'GENESIS' or p['key'] != root_pin
        or not isinstance(p['source_digest'], str) or len(p['source_digest']) != 64
        or digest(record) != genesis_pin):
        raise Refusal('pinned genesis mismatch')
    verify(root_pin, p, record['signature'])
    return {'identity': p['identity'], 'epoch': 0, 'highwater': 0, 'tip': 'GENESIS',
            'key': root_pin, 'source_digest': p['source_digest']}


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=2, isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS receipts (seq INTEGER PRIMARY KEY, record TEXT NOT NULL, hash TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS nonces (value TEXT PRIMARY KEY)')

    def close(self):
        self.db.close()

    def initialize(self, record, root_pin, genesis_pin):
        state = _state_from_genesis(record, root_pin, genesis_pin)
        with self.db:
            if self.db.execute('SELECT COUNT(*) FROM state').fetchone()[0]:
                raise Refusal('existing state cannot be reinitialized')
            self.db.execute('INSERT INTO state VALUES (1,?)', (canonical(state).decode(),))
            self.db.execute('INSERT INTO receipts VALUES (0,?,?)',
                            (canonical(record).decode(), digest(record)))
        return state

    def state(self):
        row = self.db.execute('SELECT payload FROM state WHERE id=1').fetchone()
        if row is None:
            raise Refusal('no genesis')
        return json.loads(row[0])

    def receipts(self):
        rows = self.db.execute('SELECT seq,record,hash FROM receipts ORDER BY seq').fetchall()
        if not rows or rows[0][0] != 0:
            raise Refusal('missing genesis receipt')
        for idx, (seq, raw, expected) in enumerate(rows):
            if idx != seq or digest(json.loads(raw)) != expected:
                raise Refusal('receipt corruption')
        return rows

    def check(self, root_pin, genesis_pin, external_anchor):
        rows = self.receipts()
        origin = json.loads(rows[0][1])
        state = _state_from_genesis(origin, root_pin, genesis_pin)
        consumed = set()
        for seq, raw, expected in rows[1:]:
            record = json.loads(raw)
            state = self._verify_transition(record, state, consumed)
            consumed.add(record['payload']['nonce'])
        retained = self.state()
        if state != retained:
            raise Refusal('state and history mismatch')
        saved_nonces = {r[0] for r in self.db.execute('SELECT value FROM nonces')}
        if saved_nonces != consumed:
            raise Refusal('challenge consumption mismatch')
        if not isinstance(external_anchor, dict) or set(external_anchor) != {'epoch', 'highwater', 'tip', 'key'}:
            raise Refusal('external anchor schema')
        if any(state[k] != external_anchor[k] for k in external_anchor):
            return {'decision': 'HOLD_ANCHOR', 'state': state, 'receipts': len(rows)}
        return {'decision': 'MATCH', 'state': state, 'receipts': len(rows)}

    @staticmethod
    def _verify_transition(record, state, consumed):
        if not isinstance(record, dict) or set(record) != {'payload', 'predecessor_signature', 'successor_signature'}:
            raise Refusal('transition record shape')
        p = record['payload']
        keys = {'protocol', 'identity', 'parent_tip', 'parent_highwater', 'parent_epoch',
                'new_epoch', 'new_highwater', 'new_tip', 'next_key', 'nonce', 'source_digest'}
        if not isinstance(p, dict) or set(p) != keys:
            raise Refusal('transition payload shape')
        if (p['protocol'] != 'SELF-BOUND-055/succession-v1' or p['identity'] != state['identity']
            or p['source_digest'] != state['source_digest'] or p['parent_tip'] != state['tip']
            or type(p['parent_highwater']) is not int or p['parent_highwater'] != state['highwater']
            or type(p['parent_epoch']) is not int or p['parent_epoch'] != state['epoch']
            or type(p['new_epoch']) is not int or p['new_epoch'] != state['epoch'] + 1
            or type(p['new_highwater']) is not int or p['new_highwater'] < state['highwater']
            or not isinstance(p['new_tip'], str) or not p['new_tip']
            or not isinstance(p['nonce'], str) or not p['nonce'] or p['nonce'] in consumed
            or not isinstance(p['next_key'], str) or p['next_key'] == state['key']):
            raise Refusal('invalid or replayed transition')
        verify(state['key'], p, record['predecessor_signature'])
        verify(p['next_key'], p, record['successor_signature'])
        return {'identity': state['identity'], 'epoch': p['new_epoch'],
                'highwater': p['new_highwater'], 'tip': p['new_tip'],
                'key': p['next_key'], 'source_digest': state['source_digest']}

    def admit(self, record, root_pin, genesis_pin, expected_anchor, fail_before_commit=False):
        result = self.check(root_pin, genesis_pin, expected_anchor)
        if result['decision'] != 'MATCH':
            return {'decision': 'HOLD_ANCHOR', 'state': result['state']}
        # BEGIN IMMEDIATE serializes competing writers. The previous verification is
        # repeated while the write lock is held to prevent stale state admission.
        self.db.execute('BEGIN IMMEDIATE')
        try:
            result = self.check(root_pin, genesis_pin, expected_anchor)
            if result['decision'] != 'MATCH':
                raise Refusal('stale or modified anchor')
            state = result['state']
            consumed = {r[0] for r in self.db.execute('SELECT value FROM nonces')}
            nxt = self._verify_transition(record, state, consumed)
            nonce = record['payload']['nonce']
            self.db.execute('INSERT INTO receipts VALUES (?,?,?)',
                            (result['receipts'], canonical(record).decode(), digest(record)))
            self.db.execute('INSERT INTO nonces VALUES (?)', (nonce,))
            self.db.execute('UPDATE state SET payload=? WHERE id=1', (canonical(nxt).decode(),))
            if fail_before_commit:
                raise RuntimeError('simulated precommit fault')
            self.db.commit()
            return {'decision': 'ADMITTED_LOCAL', 'state': nxt}
        except BaseException:
            self.db.rollback()
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, 'custody.db')
        self.root = Ed25519PrivateKey.generate()
        self.next = Ed25519PrivateKey.generate()
        self.third = Ed25519PrivateKey.generate()
        self.source = hashlib.sha256(b'synthetic original source').hexdigest()
        self.g = genesis(self.root, self.source)
        self.root_pin, self.genesis_pin = pub(self.root), digest(self.g)
        self.l = Ledger(self.path)
        self.s = self.l.initialize(self.g, self.root_pin, self.genesis_pin)
        self.a = {k: self.s[k] for k in ('epoch', 'highwater', 'tip', 'key')}
        self.t = transition(self.root, self.next, self.s, 'nonce-a', highwater=5, tip='TIP-5')

    def tearDown(self):
        self.l.close()
        self.folder.cleanup()

    def first(self):
        return self.l.admit(self.t, self.root_pin, self.genesis_pin, self.a)

    def test_genesis_match(self):
        self.assertEqual(self.l.check(self.root_pin, self.genesis_pin, self.a)['decision'], 'MATCH')
    def test_admit_first(self):
        self.assertEqual(self.first()['state']['highwater'], 5)
    def test_reopen_retains_key_and_highwater(self):
        nxt = self.first()['state']
        self.l.close(); self.l = Ledger(self.path)
        anchor = {k:nxt[k] for k in self.a}
        self.assertEqual(self.l.check(self.root_pin,self.genesis_pin,anchor)['decision'], 'MATCH')
    def test_replay_rejected(self):
        nxt = self.first()['state']
        with self.assertRaises(Refusal):
            self.l.admit(self.t,self.root_pin,self.genesis_pin,{k:nxt[k] for k in self.a})
    def test_two_epoch_succession(self):
        nxt = self.first()['state']
        t2 = transition(self.next,self.third,nxt,'nonce-b',highwater=9,tip='TIP-9')
        res = self.l.admit(t2,self.root_pin,self.genesis_pin,{k:nxt[k] for k in self.a})
        self.assertEqual((res['state']['epoch'], res['state']['highwater']), (2,9))
    def test_stale_external_anchor_holds(self):
        self.first()
        self.assertEqual(self.l.check(self.root_pin,self.genesis_pin,self.a)['decision'],'HOLD_ANCHOR')
    def test_lower_highwater_refused(self):
        x=transition(self.root,self.next,self.s,'nonce-a',highwater=-1)
        with self.assertRaises(Refusal): self.l.admit(x,self.root_pin,self.genesis_pin,self.a)
    def test_bad_old_signature(self):
        x=copy.deepcopy(self.t); x['predecessor_signature']=x['successor_signature']
        with self.assertRaises(Refusal): self.l.admit(x,self.root_pin,self.genesis_pin,self.a)
    def test_bad_new_signature(self):
        x=copy.deepcopy(self.t); x['successor_signature']='00'
        with self.assertRaises(Refusal): self.l.admit(x,self.root_pin,self.genesis_pin,self.a)
    def test_wrong_parent(self):
        x=copy.deepcopy(self.t); x['payload']['parent_tip']='FALSE'
        with self.assertRaises(Refusal): self.l.admit(x,self.root_pin,self.genesis_pin,self.a)
    def test_epoch_skip_rejected(self):
        x=copy.deepcopy(self.t);x['payload']['new_epoch']=3
        with self.assertRaises(Refusal): self.l.admit(x,self.root_pin,self.genesis_pin,self.a)
    def test_wrong_genesis_pin(self):
        with self.assertRaises(Refusal): self.l.check(self.root_pin,'0'*64,self.a)
    def test_wrong_root_pin(self):
        with self.assertRaises(Refusal): self.l.check(pub(self.next),self.genesis_pin,self.a)
    def test_precommit_rollback(self):
        with self.assertRaises(RuntimeError):
            self.l.admit(self.t,self.root_pin,self.genesis_pin,self.a,fail_before_commit=True)
        self.assertEqual(self.l.check(self.root_pin,self.genesis_pin,self.a)['receipts'],1)
    def test_tampered_record_rejected(self):
        self.first()
        self.l.db.execute("UPDATE receipts SET record=? WHERE seq=1", ('{}',))
        with self.assertRaises(Refusal): self.l.check(self.root_pin,self.genesis_pin,self.a)
    def test_deleted_receipt_rejected(self):
        self.first();self.l.db.execute('DELETE FROM receipts WHERE seq=1')
        with self.assertRaises(Refusal): self.l.check(self.root_pin,self.genesis_pin,self.a)
    def test_missing_nonce_rejected(self):
        self.first();self.l.db.execute('DELETE FROM nonces')
        with self.assertRaises(Refusal): self.l.check(self.root_pin,self.genesis_pin,self.a)
    def test_conflicting_successor_stale_rejected(self):
        alternative = transition(self.root,self.third,self.s,'nonce-alt',highwater=5,tip='FORK')
        self.first()
        with self.assertRaises(Refusal):
            self.l.admit(alternative,self.root_pin,self.genesis_pin,
                         {k:self.l.state()[k] for k in self.a})


if __name__ == '__main__':
    unittest.main()