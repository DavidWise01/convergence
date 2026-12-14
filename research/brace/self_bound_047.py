"""SELF-BOUND-047: process-termination SQLite recovery of a bounded custody state.

This is not a proof of physical power-loss durability or independent custody.
Run: python -W error::ResourceWarning -m unittest self_bound_047.py -v
"""
import contextlib
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class IntegrityError(ValueError):
    pass

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False)

def digest(v):
    return hashlib.sha256(canonical(v).encode()).hexdigest()

class Ledger:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS accepted(
                  id INTEGER PRIMARY KEY CHECK (id=1),
                  identity TEXT NOT NULL, highwater INTEGER NOT NULL,
                  epoch INTEGER NOT NULL, tip TEXT NOT NULL,
                  owner_key TEXT NOT NULL, state_digest TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS receipts(
                  highwater INTEGER PRIMARY KEY, parent_tip TEXT NOT NULL,
                  nonce TEXT NOT NULL UNIQUE, successor_key TEXT NOT NULL,
                  epoch INTEGER NOT NULL, digest TEXT NOT NULL UNIQUE);
                CREATE TABLE IF NOT EXISTS challenges(
                  nonce TEXT PRIMARY KEY, consumed INTEGER NOT NULL CHECK(consumed IN (0,1)));
            ''')
            if db.execute('SELECT COUNT(*) FROM accepted').fetchone()[0] == 0:
                state = {'identity':'SELF','highwater':0,'epoch':0,'tip':'GENESIS','owner_key':'ROOT'}
                db.execute('INSERT INTO accepted VALUES (1,?,?,?,?,?,?)',
                           (state['identity'],state['highwater'],state['epoch'],state['tip'],state['owner_key'],digest(state)))

    @contextlib.contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute('PRAGMA journal_mode=DELETE')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA busy_timeout=10000')
            yield db
        finally:
            db.close()

    @staticmethod
    def checked(db):
        row = db.execute('SELECT identity,highwater,epoch,tip,owner_key,state_digest FROM accepted WHERE id=1').fetchone()
        if row is None: raise IntegrityError('missing accepted state')
        identity,highwater,epoch,tip,owner_key,recorded = row
        if not identity or not owner_key or type(highwater) is not int or type(epoch) is not int or highwater<0 or epoch<0:
            raise IntegrityError('invalid state')
        state = dict(identity=identity,highwater=highwater,epoch=epoch,tip=tip,owner_key=owner_key)
        if digest(state)!=recorded: raise IntegrityError('accepted digest mismatch')
        receipts=db.execute('SELECT highwater,parent_tip,nonce,successor_key,epoch,digest FROM receipts ORDER BY highwater').fetchall()
        if len(receipts)!=highwater: raise IntegrityError('highwater mismatch')
        parent='GENESIS'; last_owner='ROOT'
        for i,(seq,p,nonce,new_key,e,rd) in enumerate(receipts,1):
            payload={'highwater':seq,'parent_tip':p,'nonce':nonce,'successor_key':new_key,'epoch':e}
            if seq!=i or p!=parent or e!=i or digest(payload)!=rd:
                raise IntegrityError('receipt chain mismatch')
            if db.execute('SELECT consumed FROM challenges WHERE nonce=?',(nonce,)).fetchone()!=(1,):
                raise IntegrityError('challenge inconsistency')
            parent=rd;last_owner=new_key
        if parent!=tip or highwater!=epoch or last_owner!=owner_key:
            raise IntegrityError('tip or key mismatch')
        return state

    def read(self, anchor=None):
        with self.connect() as db: state=self.checked(db)
        if anchor is not None and state != anchor:
            raise IntegrityError('external pinned state mismatch')
        return state

    def issue(self, nonce):
        if not isinstance(nonce,str) or not nonce:raise ValueError('nonce')
        with self.connect() as db:
            db.execute('INSERT INTO challenges(nonce,consumed) VALUES (?,0)',(nonce,))

    def advance(self, expected, nonce, successor, authorized=True, evidence=True, crash_point=None):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                state=self.checked(db)
                if state!=expected:
                    db.execute('ROLLBACK');return 'HOLD_STALE',state
                if not authorized or not isinstance(successor,str) or not successor or successor==state['owner_key']:
                    db.execute('ROLLBACK');return 'REJECT',state
                if not evidence:
                    db.execute('ROLLBACK');return 'HOLD_EVIDENCE',state
                if db.execute('SELECT consumed FROM challenges WHERE nonce=?',(nonce,)).fetchone()!=(0,):
                    db.execute('ROLLBACK');return 'REJECT_REPLAY',state
                seq=state['highwater']+1
                payload={'highwater':seq,'parent_tip':state['tip'],'nonce':nonce,
                         'successor_key':successor,'epoch':state['epoch']+1}
                tip=digest(payload)
                db.execute('INSERT INTO receipts VALUES (?,?,?,?,?,?)',
                           (seq,state['tip'],nonce,successor,state['epoch']+1,tip))
                db.execute('UPDATE challenges SET consumed=1 WHERE nonce=?',(nonce,))
                new={**state,'highwater':seq,'epoch':seq,'tip':tip,'owner_key':successor}
                db.execute('UPDATE accepted SET highwater=?,epoch=?,tip=?,owner_key=?,state_digest=? WHERE id=1',
                           (seq,seq,tip,successor,digest(new)))
                if crash_point=='before_commit': os._exit(37)
                db.execute('COMMIT')
                if crash_point=='after_commit': os._exit(38)
                return 'ADMITTED',new
            except BaseException:
                db.execute('ROLLBACK')
                raise

def run_worker(db_path,crash_point,expected,nonce,successor):
    command=[sys.executable,os.path.abspath(__file__),'--worker',str(db_path),crash_point,
             canonical(expected),nonce,successor]
    return subprocess.run(command,capture_output=True,text=True,timeout=20,check=False)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'ledger.sqlite'
        self.l=Ledger(self.path)
        self.start=self.l.read()
        self.l.issue('n1')

    def test_genesis(self):self.assertEqual(self.start['tip'],'GENESIS')
    def test_normal_commit_and_reopen(self):
        outcome,new=self.l.advance(self.start,'n1','K1')
        self.assertEqual(outcome,'ADMITTED');self.assertEqual(Ledger(self.path).read(),new)
    def test_real_process_termination_before_commit(self):
        child=run_worker(self.path,'before_commit',self.start,'n1','K1')
        self.assertEqual(child.returncode,37)
        self.assertEqual(Ledger(self.path).read(),self.start)
        self.assertEqual(Ledger(self.path).advance(self.start,'n1','K1')[0],'ADMITTED')
    def test_real_process_termination_after_commit(self):
        child=run_worker(self.path,'after_commit',self.start,'n1','K1')
        self.assertEqual(child.returncode,38)
        self.assertEqual(Ledger(self.path).read()['highwater'],1)
    def test_replay_after_process_exit(self):
        run_worker(self.path,'after_commit',self.start,'n1','K1')
        latest=Ledger(self.path).read()
        self.assertEqual(Ledger(self.path).advance(latest,'n1','K2')[0],'REJECT_REPLAY')
    def test_stale_predecessor(self):
        self.l.advance(self.start,'n1','K1')
        self.assertEqual(self.l.advance(self.start,'n1','K2')[0],'HOLD_STALE')
    def test_unverified_evidence(self):self.assertEqual(self.l.advance(self.start,'n1','K1',evidence=False)[0],'HOLD_EVIDENCE')
    def test_unauthorized(self):self.assertEqual(self.l.advance(self.start,'n1','K1',authorized=False)[0],'REJECT')
    def test_rejection_preserves_nonce(self):
        self.l.advance(self.start,'n1','K1',authorized=False)
        self.assertEqual(self.l.advance(self.start,'n1','K1')[0],'ADMITTED')
    def test_external_anchor_mismatch(self):
        with self.assertRaises(IntegrityError):self.l.read(anchor={**self.start,'tip':'WRONG'})
    def test_second_epoch_restart(self):
        _,first=self.l.advance(self.start,'n1','K1')
        Ledger(self.path).issue('n2')
        child=run_worker(self.path,'after_commit',first,'n2','K2')
        self.assertEqual(child.returncode,38)
        self.assertEqual((Ledger(self.path).read()['epoch'],Ledger(self.path).read()['owner_key']),(2,'K2'))
    def test_tampered_tip_detected(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db:db.execute("UPDATE accepted SET tip='BAD' WHERE id=1");db.commit()
        with self.assertRaises(IntegrityError):self.l.read()
    def test_deleted_receipt_detected(self):
        self.l.advance(self.start,'n1','K1')
        with contextlib.closing(sqlite3.connect(self.path)) as db:db.execute('DELETE FROM receipts');db.commit()
        with self.assertRaises(IntegrityError):self.l.read()
    def test_unconsumed_record_detected(self):
        self.l.advance(self.start,'n1','K1')
        with contextlib.closing(sqlite3.connect(self.path)) as db:db.execute("UPDATE challenges SET consumed=0 WHERE nonce='n1'");db.commit()
        with self.assertRaises(IntegrityError):self.l.read()

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        _,_,db,point,expected,nonce,new=sys.argv
        answer=Ledger(db).advance(json.loads(expected),nonce,new,crash_point=point)
        print(answer[0]);sys.exit(0)
    unittest.main()