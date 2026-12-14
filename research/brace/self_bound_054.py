"""SELF-BOUND-054: signed external highwater versus retained SQLite history.

Synthetic, locally controlled Ed25519 witness keys and checkpoints only.
No real independent custody, physical power-loss or external finality claimed.
Run: python -W error::ResourceWarning -m unittest self_bound_054.py -v
"""
import copy
import contextlib
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canonical(o):
    return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def public(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def signed_checkpoint(key, witness, seq, tip, genesis):
    p={'protocol':'SELF-BOUND-054/checkpoint-v1','witness':witness,'seq':seq,'tip':tip,'genesis':genesis}
    return {'payload':p,'signature':key.sign(canonical(p)).hex()}

def init(path, genesis):
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS history (seq INTEGER PRIMARY KEY, prev TEXT NOT NULL, event TEXT NOT NULL, tip TEXT NOT NULL)')
        previous=db.execute("SELECT value FROM meta WHERE name='genesis'").fetchone()
        if previous is None:
            db.execute('INSERT INTO meta(name,value) VALUES(?,?)',('genesis',genesis))
        elif previous[0]!=genesis:
            raise Refusal('genesis mismatch')

def append(path, event):
    if not isinstance(event,str) or not event:
        raise Refusal('invalid event')
    with contextlib.closing(sqlite3.connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        genesis=db.execute("SELECT value FROM meta WHERE name='genesis'").fetchone()
        if genesis is None: raise Refusal('missing genesis')
        row=db.execute('SELECT seq,tip FROM history ORDER BY seq DESC LIMIT 1').fetchone()
        seq=row[0]+1 if row else 1
        prev=row[1] if row else genesis[0]
        tip=sha(canonical({'seq':seq,'prev':prev,'event':event}))
        db.execute('INSERT INTO history(seq,prev,event,tip) VALUES(?,?,?,?)',(seq,prev,event,tip))
        return {'seq':seq,'tip':tip,'genesis':genesis[0]}

def read_state(path):
    # Read-only recovery: independently recalculate every retained receipt.
    uri=Path(path).absolute().as_uri()+'?mode=ro'
    with contextlib.closing(sqlite3.connect(uri,uri=True)) as db:
        row=db.execute("SELECT value FROM meta WHERE name='genesis'").fetchone()
        if not row: raise Refusal('missing genesis')
        genesis=row[0]
        prior=genesis; seq=0
        for n,prev,event,tip in db.execute('SELECT seq,prev,event,tip FROM history ORDER BY seq'):
            if type(n) is not int or n!=seq+1 or prev!=prior or tip!=sha(canonical({'seq':n,'prev':prev,'event':event})):
                raise Refusal('invalid history chain')
            seq=n; prior=tip
        return {'genesis':genesis,'seq':seq,'tip':prior}

def verify_witness(record, pinned_name, pinned_key, pinned_genesis):
    if not isinstance(record,dict) or set(record)!={'payload','signature'}: raise Refusal('checkpoint schema')
    p=record['payload']
    if not isinstance(p,dict) or set(p)!={'protocol','witness','seq','tip','genesis'}:
        raise Refusal('payload schema')
    if p['protocol']!='SELF-BOUND-054/checkpoint-v1' or p['witness']!=pinned_name or p['genesis']!=pinned_genesis:
        raise Refusal('untrusted witness or genesis')
    if type(p['seq']) is not int or p['seq']<0 or not isinstance(p['tip'],str) or len(p['tip'])!=64:
        raise Refusal('invalid highwater')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pinned_key)).verify(bytes.fromhex(record['signature']),canonical(p))
    except Exception as exc:
        raise Refusal('invalid witness signature') from exc
    return p

def reconcile(path, records, pins, trusted_genesis):
    """Never mutates ledger. Two separately configured witness identities required."""
    if not isinstance(pins,dict) or len(pins)<2 or not isinstance(records,dict) or set(records)!=set(pins):
        raise Refusal('missing/unknown witness')
    if len(set(pins.values()))!=len(pins): raise Refusal('duplicate witness public key')
    claims=[]
    for name in sorted(pins):
        if not isinstance(name,str) or not name: raise Refusal('bad witness identity')
        claims.append(verify_witness(records[name],name,pins[name],trusted_genesis))
    # Conflicting witnessed histories are retained, not selected by majority.
    if len({(p['seq'],p['tip']) for p in claims})>1:
        return {'decision':'HOLD_CONFLICT','claims':claims,'local':read_state(path),'external_finality':'HOLD'}
    local=read_state(path)
    if local['genesis']!=trusted_genesis: raise Refusal('local genesis mismatch')
    w=claims[0]
    if local['seq']<w['seq']:
        decision='HOLD_ROLLBACK'
    elif local['seq']>w['seq']:
        decision='HOLD_UNWITNESSED'
    elif local['tip']!=w['tip']:
        decision='HOLD_FORK'
    else:
        decision='MATCHED_HIGHWATER'
    return {'decision':decision,'claims':claims,'local':local,'independence':'NOT ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'ledger.sqlite3'
        self.genesis=sha(b'original genesis fixture')
        init(self.path,self.genesis)
        self.keys={x:Ed25519PrivateKey.generate() for x in ('north','south')}
        self.pins={n:public(k) for n,k in self.keys.items()}
        self.current=append(self.path,'A')
        self.records=self.sign(self.current)
    def tearDown(self):self.tmp.cleanup()
    def sign(self,state):
        return {n:signed_checkpoint(k,n,state['seq'],state['tip'],state['genesis']) for n,k in self.keys.items()}
    def check(self,**kw):
        return reconcile(kw.get('path',self.path),kw.get('records',self.records),kw.get('pins',self.pins),kw.get('genesis',self.genesis))
    def test_match(self): self.assertEqual(self.check()['decision'],'MATCHED_HIGHWATER')
    def test_reopen(self): self.assertEqual(read_state(self.path),self.current)
    def test_prior_checkpoint_after_append(self):
        append(self.path,'B');self.assertEqual(self.check()['decision'],'HOLD_UNWITNESSED')
    def test_signed_future_after_local_truncation(self):
        state=append(self.path,'B');records=self.sign(state)
        with contextlib.closing(sqlite3.connect(self.path)) as db, db:db.execute('DELETE FROM history WHERE seq=2')
        self.assertEqual(self.check(records=records)['decision'],'HOLD_ROLLBACK')
    def test_fork_at_same_highwater(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db, db:
            old=self.genesis;tip=sha(canonical({'seq':1,'prev':old,'event':'FORK'}))
            db.execute('UPDATE history SET event=?,tip=? WHERE seq=1',('FORK',tip))
        self.assertEqual(self.check()['decision'],'HOLD_FORK')
    def test_invalid_chain(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db, db:db.execute('UPDATE history SET event=? WHERE seq=1',('TAMPER',))
        with self.assertRaises(Refusal):self.check()
    def test_genesis_substitution(self):
        with self.assertRaises(Refusal):self.check(genesis=sha(b'fake genesis'))
    def test_forged_signature(self):
        r=copy.deepcopy(self.records);r['north']['signature']='00'
        with self.assertRaises(Refusal):self.check(records=r)
    def test_substituted_key(self):
        pins=dict(self.pins);pins['north']=public(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):self.check(pins=pins)
    def test_duplicate_enrolled_key(self):
        pins=dict(self.pins);pins['south']=pins['north']
        with self.assertRaises(Refusal):self.check(pins=pins)
    def test_missing_witness(self):
        with self.assertRaises(Refusal):self.check(records={'north':self.records['north']})
    def test_conflicting_valid_highwaters(self):
        r=copy.deepcopy(self.records);future=append(self.path,'B')
        r['south']=signed_checkpoint(self.keys['south'],'south',future['seq'],future['tip'],self.genesis)
        v=self.check(records=r);self.assertEqual(v['decision'],'HOLD_CONFLICT');self.assertEqual(len(v['claims']),2)
    def test_conflicting_valid_tips(self):
        r=copy.deepcopy(self.records);other=sha(b'other tip')
        r['south']=signed_checkpoint(self.keys['south'],'south',1,other,self.genesis)
        self.assertEqual(self.check(records=r)['decision'],'HOLD_CONFLICT')
    def test_wrong_witness_identity(self):
        r=copy.deepcopy(self.records);r['north']=signed_checkpoint(self.keys['north'],'south',1,self.current['tip'],self.genesis)
        with self.assertRaises(Refusal):self.check(records=r)
    def test_nonnumeric_highwater(self):
        r=copy.deepcopy(self.records);r['north']=signed_checkpoint(self.keys['north'],'north',True,self.current['tip'],self.genesis)
        with self.assertRaises(Refusal):self.check(records=r)
    def test_no_writes_on_reconciliation(self):
        before=self.path.read_bytes();self.check();self.assertEqual(self.path.read_bytes(),before)
    def test_witness_genesis_mismatch(self):
        r=copy.deepcopy(self.records);r['south']=signed_checkpoint(self.keys['south'],'south',1,self.current['tip'],sha(b'false'))
        with self.assertRaises(Refusal):self.check(records=r)
    def test_missing_history_table(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db, db:db.execute('DROP TABLE history')
        with self.assertRaises(sqlite3.DatabaseError):self.check()

if __name__=='__main__': unittest.main()