"""SELF-BOUND-036: SQLite-backed bounded admission demo; NOT authenticated custody.

Run: python -m unittest self_bound_036.py -v
"""
from __future__ import annotations
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)


def sha(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()


class StoreError(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS accepted (
              id INTEGER PRIMARY KEY CHECK (id=1), identity TEXT NOT NULL,
              state INTEGER NOT NULL, resource INTEGER NOT NULL,
              ordinal INTEGER NOT NULL, tip TEXT NOT NULL, state_digest TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS receipts (
              ordinal INTEGER PRIMARY KEY, parent TEXT NOT NULL, nonce TEXT NOT NULL UNIQUE,
              state_digest TEXT NOT NULL, digest TEXT NOT NULL UNIQUE
            );
            ''')
            row = db.execute('SELECT count(*) FROM accepted').fetchone()[0]
            if row == 0:
                state = {'identity': 'SELF', 'state': 4, 'resource': 100, 'ordinal': 0, 'tip': 'GENESIS'}
                db.execute('INSERT INTO accepted VALUES (1,?,?,?,?,?,?)',
                           (state['identity'], state['state'], state['resource'], state['ordinal'], state['tip'], sha(state)))

    def _connect(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        db.execute('PRAGMA synchronous=FULL')
        db.execute('PRAGMA busy_timeout=5000')
        return db

    @staticmethod
    def _snapshot(db):
        row = db.execute('SELECT identity,state,resource,ordinal,tip,state_digest FROM accepted WHERE id=1').fetchone()
        if row is None:
            raise StoreError('missing accepted baseline')
        identity, state, resource, ordinal, tip, digest = row
        value = {'identity': identity, 'state': state, 'resource': resource, 'ordinal': ordinal, 'tip': tip}
        if digest != sha(value):
            raise StoreError('accepted-state tampering')
        receipts = db.execute('SELECT ordinal,parent,nonce,state_digest,digest FROM receipts ORDER BY ordinal').fetchall()
        if len(receipts) != ordinal:
            raise StoreError('history length mismatch')
        parent = 'GENESIS'
        for idx, (seq, prev, nonce, state_digest, receipt_digest) in enumerate(receipts, 1):
            payload = {'ordinal': seq, 'parent': prev, 'nonce': nonce, 'state_digest': state_digest}
            if seq != idx or prev != parent or sha(payload) != receipt_digest:
                raise StoreError('historical receipt mismatch')
            parent = receipt_digest
        if parent != tip:
            raise StoreError('retained tip mismatch')
        return value

    def read(self):
        with self._connect() as db:
            return self._snapshot(db)

    def propose(self, delta=2, gain=20, cost=10, loss=1, nonce='n1',
                authorized=True, evidence_verified=True, minimum_reserve=10,
                expected_tip=None, inject_failure=False):
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                current = self._snapshot(db)
                if expected_tip is not None and expected_tip != current['tip']:
                    db.execute('ROLLBACK'); return 'HOLD', current
                if not nonce or not authorized:
                    db.execute('ROLLBACK'); return 'REJECT', current
                if not evidence_verified:
                    db.execute('ROLLBACK'); return 'HOLD', current
                nums = (delta, gain, cost, loss, minimum_reserve)
                if any(type(x) is not int for x in nums) or min(gain, cost, loss, minimum_reserve) < 0:
                    db.execute('ROLLBACK'); return 'REJECT', current
                if db.execute('SELECT 1 FROM receipts WHERE nonce=?', (nonce,)).fetchone():
                    db.execute('ROLLBACK'); return 'REJECT', current
                resource = current['resource'] + gain - cost - loss
                if resource < minimum_reserve:
                    db.execute('ROLLBACK'); return 'REJECT', current
                nxt = {'identity': current['identity'], 'state': current['state'] + delta,
                       'resource': resource, 'ordinal': current['ordinal'] + 1}
                state_digest = sha(nxt)
                receipt = {'ordinal': nxt['ordinal'], 'parent': current['tip'], 'nonce': nonce,
                           'state_digest': state_digest}
                tip = sha(receipt)
                db.execute('INSERT INTO receipts VALUES (?,?,?,?,?)',
                           (nxt['ordinal'], current['tip'], nonce, state_digest, tip))
                value = {**nxt, 'tip': tip}
                db.execute('UPDATE accepted SET state=?,resource=?,ordinal=?,tip=?,state_digest=? WHERE id=1',
                           (nxt['state'], resource, nxt['ordinal'], tip, sha(value)))
                if inject_failure:
                    raise StoreError('simulated failure before commit')
                db.execute('COMMIT')
                return 'ACCEPT', value
            except Exception:
                db.execute('ROLLBACK')
                raise


class Qualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'ledger.db'
        self.s = Store(self.path)

    def test_initial_state(self):
        self.assertEqual(self.s.read(), {'identity':'SELF','state':4,'resource':100,'ordinal':0,'tip':'GENESIS'})

    def test_commit_reopen(self):
        decision, value = self.s.propose()
        self.assertEqual((decision, value['state'], value['resource'], value['ordinal']), ('ACCEPT',6,109,1))
        self.assertEqual(Store(self.path).read(), value)

    def test_replay_cross_session(self):
        self.s.propose()
        decision, state = Store(self.path).propose()
        self.assertEqual(decision, 'REJECT')
        self.assertEqual(state['ordinal'], 1)

    def test_distinct_successor(self):
        _, v = self.s.propose()
        decision, successor = Store(self.path).propose(nonce='n2', expected_tip=v['tip'])
        self.assertEqual((decision, successor['ordinal'], successor['state']), ('ACCEPT', 2, 8))

    def test_stale_parent_holds(self):
        self.s.propose()
        self.assertEqual(self.s.propose(nonce='n2', expected_tip='GENESIS')[0], 'HOLD')
        self.assertEqual(self.s.read()['ordinal'], 1)

    def test_authority_rejection(self):
        self.assertEqual(self.s.propose(authorized=False)[0], 'REJECT')
        self.assertEqual(self.s.read()['ordinal'], 0)

    def test_missing_evidence_holds(self):
        self.assertEqual(self.s.propose(evidence_verified=False)[0], 'HOLD')

    def test_resource_floor(self):
        self.assertEqual(self.s.propose(cost=200)[0], 'REJECT')
        self.assertEqual(self.s.read()['resource'], 100)

    def test_invalid_units(self):
        for opts in ({'gain':-1},{'cost':2.2},{'loss':True}):
            self.assertEqual(self.s.propose(**opts)[0], 'REJECT')

    def test_crash_before_commit(self):
        with self.assertRaises(StoreError):
            self.s.propose(inject_failure=True)
        self.assertEqual(Store(self.path).read()['ordinal'], 0)
        self.assertEqual(Store(self.path).propose()[0], 'ACCEPT')

    def test_state_tampering_detected(self):
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE accepted SET state=99 WHERE id=1')
        with self.assertRaisesRegex(StoreError, 'tampering'):
            self.s.read()

    def test_history_tampering_detected(self):
        self.s.propose()
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE receipts SET parent='FAKE' WHERE ordinal=1")
        with self.assertRaisesRegex(StoreError, 'historical'):
            self.s.read()

    def test_deleted_receipt_detected(self):
        self.s.propose()
        with sqlite3.connect(self.path) as db:
            db.execute('DELETE FROM receipts WHERE ordinal=1')
        with self.assertRaisesRegex(StoreError, 'history length'):
            self.s.read()


if __name__ == '__main__':
    unittest.main()
