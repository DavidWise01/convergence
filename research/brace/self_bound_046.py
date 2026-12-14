"""SELF-BOUND-046: atomic local custody bridge using anchored signed proposals.

Only a local SQLite transaction model. External authority and custody remain unproven.
Run: python -W error::ResourceWarning -m unittest self_bound_046.py -v
"""
from __future__ import annotations
import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager, closing
from pathlib import Path

from self_bound_045 import genesis, proposal, verify_root, adjudicate, public, Refusal
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

class CustodyError(ValueError):
    pass

def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)

def hash_of(value):
    return hashlib.sha256(raw(value).encode()).hexdigest()

class CustodyBridge:
    """Atomic SQLite model of successor authority + highwater + nonce use.

    The trusted root and genesis record are caller-pinned inputs, not remotely acquired.
    """
    def __init__(self, db_path, genesis_record, trusted_root):
        self.path = str(db_path)
        self.genesis_record = genesis_record
        self.trusted_root = trusted_root
        root = verify_root(genesis_record, trusted_root)
        with self.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS accepted (
                    id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS challenges (
                    nonce TEXT PRIMARY KEY, status TEXT NOT NULL
                    CHECK(status IN ('available','consumed')));
                CREATE TABLE IF NOT EXISTS proposals (
                    digest TEXT PRIMARY KEY, parent_tip TEXT NOT NULL,
                    highwater INTEGER NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS admissions (
                    highwater INTEGER PRIMARY KEY, predecessor TEXT NOT NULL,
                    nonce TEXT NOT NULL UNIQUE, proposal_digest TEXT NOT NULL,
                    accepted TEXT NOT NULL, accepted_sha256 TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
                    highwater INTEGER NOT NULL, parent_tip TEXT NOT NULL,
                    evidence_sha256 TEXT NOT NULL);
            ''')
            if db.execute('SELECT COUNT(*) FROM accepted').fetchone()[0] == 0:
                db.execute('INSERT INTO accepted VALUES (1,?,?)',
                           (raw(root), hash_of(root)))
        self.read()

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        try:
            db.execute('PRAGMA busy_timeout=5000')
            db.execute('PRAGMA synchronous=FULL')
            yield db
        finally:
            db.close()

    def _read(self, db):
        row = db.execute('SELECT payload,payload_sha256 FROM accepted WHERE id=1').fetchone()
        if not row:
            raise CustodyError('missing accepted state')
        try:
            accepted = json.loads(row[0])
        except (json.JSONDecodeError, TypeError) as exc:
            raise CustodyError('invalid stored accepted state') from exc
        if hash_of(accepted) != row[1]:
            raise CustodyError('accepted digest mismatch')
        root = verify_root(self.genesis_record, self.trusted_root)
        prior = root
        admissions = db.execute('''SELECT highwater, predecessor, nonce, proposal_digest,
            accepted, accepted_sha256 FROM admissions ORDER BY highwater''').fetchall()
        for ordinal, row_parent, nonce, record_digest, state_json, state_digest in admissions:
            if type(ordinal) is not int or ordinal != prior['highwater'] + 1 or row_parent != prior['tip']:
                raise CustodyError('history predecessor mismatch')
            r = db.execute('SELECT payload FROM proposals WHERE digest=?', (record_digest,)).fetchone()
            if not r:
                raise CustodyError('missing historical proposal')
            try:
                candidate = json.loads(r[0])
                stored_state = json.loads(state_json)
            except (json.JSONDecodeError, TypeError) as exc:
                raise CustodyError('invalid history') from exc
            if hash_of(candidate) != record_digest or hash_of(stored_state) != state_digest:
                raise CustodyError('historical digest mismatch')
            try:
                result = adjudicate(self.genesis_record, self.trusted_root, prior,
                                  [candidate], {nonce},
                                  {k: prior[k] for k in ('tip','highwater','epoch')})
            except Refusal as exc:
                raise CustodyError('historical signature or lineage mismatch') from exc
            if result['decision'] != 'QUALIFIED_PROPOSAL' or result['state'] != stored_state or result['consumed'] != [nonce]:
                raise CustodyError('invalid historical admission')
            if db.execute('SELECT status FROM challenges WHERE nonce=?', (nonce,)).fetchone() != ('consumed',):
                raise CustodyError('challenge ledger inconsistent')
            prior = stored_state
        if accepted != prior:
            raise CustodyError('accepted highwater or tip mismatch')
        return accepted

    def read(self):
        with self.db() as db:
            return self._read(db)

    def issue(self, nonce):
        if not isinstance(nonce, str) or not nonce:
            raise CustodyError('invalid challenge')
        with self.db() as db:
            db.execute('INSERT INTO challenges VALUES (?,?)', (nonce, 'available'))

    def offer(self, candidate):
        if not isinstance(candidate, dict) or not isinstance(candidate.get('payload'), dict):
            raise CustodyError('invalid candidate')
        p = candidate['payload']
        if not all(k in p for k in ('parent_tip', 'highwater')) or type(p['highwater']) is not int:
            raise CustodyError('invalid candidate predecessor')
        dg = hash_of(candidate)
        with self.db() as db:
            db.execute('INSERT OR IGNORE INTO proposals VALUES (?,?,?,?)',
                       (dg, p['parent_tip'], p['highwater'], raw(candidate)))
        return dg

    def reconcile(self, pinned_anchor, inject_failure=False):
        """Retains a HOLD conflict; accepted admission and nonce use are one transaction."""
        if not isinstance(pinned_anchor, dict) or set(pinned_anchor) != {'tip','highwater','epoch'}:
            raise CustodyError('invalid external pin')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                accepted = self._read(db)
                if any(pinned_anchor[k] != accepted[k] for k in pinned_anchor):
                    db.execute('ROLLBACK')
                    return 'HOLD_ANCHOR', accepted
                rows = db.execute('''SELECT digest,payload FROM proposals
                    WHERE parent_tip=? AND highwater=? ORDER BY digest''',
                    (accepted['tip'], accepted['highwater'])).fetchall()
                if not rows:
                    db.execute('ROLLBACK')
                    return 'HOLD_MISSING', accepted
                candidates = []
                for dg, payload in rows:
                    try:
                        c = json.loads(payload)
                    except (json.JSONDecodeError, TypeError) as exc:
                        raise CustodyError('invalid stored proposal') from exc
                    if hash_of(c) != dg:
                        raise CustodyError('stored proposal digest mismatch')
                    candidates.append(c)
                available = {x[0] for x in db.execute("SELECT nonce FROM challenges WHERE status='available'")}
                try:
                    result = adjudicate(self.genesis_record, self.trusted_root, accepted,
                                        candidates, available, pinned_anchor)
                except Refusal as exc:
                    raise CustodyError('invalid or replayed successor') from exc
                decision = result['decision']
                if decision == 'HOLD_CONFLICT':
                    evidence = hash_of({'anchor': pinned_anchor,
                                        'candidates': result['competing_digests']})
                    db.execute('INSERT INTO decisions(kind,highwater,parent_tip,evidence_sha256) VALUES (?,?,?,?)',
                               ('HOLD_CONFLICT',accepted['highwater'],accepted['tip'],evidence))
                    db.execute('COMMIT')
                    return 'HOLD_CONFLICT', accepted
                if decision != 'QUALIFIED_PROPOSAL':
                    db.execute('ROLLBACK')
                    return decision, accepted
                nxt = result['state']
                nonce = result['consumed'][0]
                rec = candidates[0]
                rec_digest = hash_of(rec)
                if db.execute('UPDATE challenges SET status=? WHERE nonce=? AND status=?',
                              ('consumed', nonce, 'available')).rowcount != 1:
                    raise CustodyError('challenge race')
                db.execute('INSERT INTO admissions VALUES (?,?,?,?,?,?)',
                           (nxt['highwater'], accepted['tip'],nonce,rec_digest,raw(nxt),hash_of(nxt)))
                db.execute('UPDATE accepted SET payload=?,payload_sha256=? WHERE id=1',
                           (raw(nxt),hash_of(nxt)))
                db.execute('INSERT INTO decisions(kind,highwater,parent_tip,evidence_sha256) VALUES (?,?,?,?)',
                           ('ADMITTED', nxt['highwater'], accepted['tip'], rec_digest))
                if inject_failure:
                    raise CustodyError('injected before-commit failure')
                db.execute('COMMIT')
                return 'ADMITTED', nxt
            except Exception:
                db.execute('ROLLBACK')
                raise

    def decisions(self):
        with self.db() as db:
            return db.execute('SELECT kind,highwater,parent_tip,evidence_sha256 FROM decisions ORDER BY id').fetchall()

class Qualification(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.path = Path(t.name)/'custody.db'
        self.root = Ed25519PrivateKey.generate()
        self.next_key = Ed25519PrivateKey.generate()
        self.g = genesis(self.root)
        self.bridge = CustodyBridge(self.path, self.g, public(self.root))
        self.initial = self.bridge.read()
        self.bridge.issue('nonce1')
        self.c = proposal(self.root,self.next_key,self.initial,'nonce1')
        self.pin = {'tip':'GENESIS','highwater':0,'epoch':0}
    def reopened(self):
        return CustodyBridge(self.path,self.g,public(self.root))
    def test_genesis_readback(self):
        self.assertEqual((self.initial['highwater'],self.initial['epoch']),(0,0))
    def test_atomic_successor(self):
        self.bridge.offer(self.c)
        decision,nxt=self.bridge.reconcile(self.pin)
        self.assertEqual((decision,nxt['highwater'],nxt['epoch']),('ADMITTED',1,1))
    def test_reopen_after_commit(self):
        self.bridge.offer(self.c);_,nxt=self.bridge.reconcile(self.pin)
        self.assertEqual(self.reopened().read(),nxt)
    def test_one_use_nonce_after_restart(self):
        self.bridge.offer(self.c);self.bridge.reconcile(self.pin)
        self.assertEqual(self.reopened().reconcile(self.pin)[0],'HOLD_ANCHOR')
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT status FROM challenges WHERE nonce='nonce1'").fetchone()[0],'consumed')
    def test_second_epoch(self):
        self.bridge.offer(self.c);_,nxt=self.bridge.reconcile(self.pin)
        self.bridge.issue('nonce2')
        next2 = Ed25519PrivateKey.generate()
        self.bridge.offer(proposal(self.next_key,next2,nxt,'nonce2'))
        pin={'tip':nxt['tip'],'highwater':1,'epoch':1}
        self.assertEqual(self.reopened().reconcile(pin)[1]['highwater'],2)
    def test_wrong_anchor_holds(self):
        self.bridge.offer(self.c)
        self.assertEqual(self.bridge.reconcile({'tip':'wrong','highwater':0,'epoch':0})[0],'HOLD_ANCHOR')
    def test_missing_candidate_holds(self):
        self.assertEqual(self.bridge.reconcile(self.pin)[0],'HOLD_MISSING')
    def test_conflict_persisted(self):
        self.bridge.offer(self.c)
        n2=Ed25519PrivateKey.generate();self.bridge.issue('nonce2')
        self.bridge.offer(proposal(self.root,n2,self.initial,'nonce2','other'))
        decision,state=self.bridge.reconcile(self.pin)
        self.assertEqual((decision,state),('HOLD_CONFLICT',self.initial))
        self.assertEqual(self.reopened().decisions()[0][0],'HOLD_CONFLICT')
    def test_conflict_consumes_zero_nonces(self):
        self.bridge.offer(self.c)
        n2=Ed25519PrivateKey.generate();self.bridge.issue('nonce2')
        self.bridge.offer(proposal(self.root,n2,self.initial,'nonce2','other'))
        self.bridge.reconcile(self.pin)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM challenges WHERE status='consumed'").fetchone()[0],0)
    def test_invalid_old_signature(self):
        c=json.loads(raw(self.c));c['old_signature']=c['new_signature']
        self.bridge.offer(c)
        with self.assertRaises(CustodyError):self.bridge.reconcile(self.pin)
        self.assertEqual(self.bridge.read(),self.initial)
    def test_invalid_new_signature(self):
        c=json.loads(raw(self.c));c['new_signature']='00'
        self.bridge.offer(c)
        with self.assertRaises(CustodyError):self.bridge.reconcile(self.pin)
    def test_unissued_challenge(self):
        c=proposal(self.root,self.next_key,self.initial,'not-issued')
        self.bridge.offer(c)
        with self.assertRaises(CustodyError):self.bridge.reconcile(self.pin)
    def test_duplicate_offer_idempotent(self):
        self.bridge.offer(self.c);self.bridge.offer(self.c)
        self.assertEqual(self.bridge.reconcile(self.pin)[0],'ADMITTED')
    def test_precommit_exception_rolls_back(self):
        self.bridge.offer(self.c)
        with self.assertRaises(CustodyError):self.bridge.reconcile(self.pin,inject_failure=True)
        self.assertEqual(self.reopened().read(),self.initial)
        self.assertEqual(self.reopened().reconcile(self.pin)[0],'ADMITTED')
    def test_stored_history_tamper_detection(self):
        self.bridge.offer(self.c);self.bridge.reconcile(self.pin)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE admissions SET nonce='rewritten' WHERE highwater=1");db.commit()
        with self.assertRaises(CustodyError):self.bridge.read()
    def test_corrupted_accepted_digest(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE accepted SET payload_sha256='bad'");db.commit()
        with self.assertRaises(CustodyError):self.bridge.read()
    def test_deleted_admission_detection(self):
        self.bridge.offer(self.c);self.bridge.reconcile(self.pin)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('DELETE FROM admissions');db.commit()
        with self.assertRaises(CustodyError):self.bridge.read()
    def test_consumed_nonce_tamper_detection(self):
        self.bridge.offer(self.c);self.bridge.reconcile(self.pin)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE challenges SET status='available' WHERE nonce='nonce1'");db.commit()
        with self.assertRaises(CustodyError):self.bridge.read()
    def test_genesis_substitution_rejected(self):
        bad=Ed25519PrivateKey.generate()
        with self.assertRaises(Refusal):CustodyBridge(self.path,self.g,public(bad))
    def test_initial_proposal_does_not_mutate_accepted(self):
        self.bridge.offer(self.c)
        self.assertEqual(self.bridge.read(),self.initial)

if __name__=='__main__':unittest.main()