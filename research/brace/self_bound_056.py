"""SELF-BOUND-056: dual-domain signed Josephson-phase *analogy* witness rotation.

The phase is a dimensionless simulation tick, not a measured Josephson current.
Trust roots and separate governance are NOT independently established.
Run: python -W error::ResourceWarning -m unittest self_bound_056.py -v
"""
from __future__ import annotations
import copy
from contextlib import closing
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

def canon(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def digest(obj):
    return hashlib.sha256(canon(obj)).hexdigest()

def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def sign(k,obj):
    return k.sign(canon(obj)).hex()

def verify(key,obj,sig):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(sig),canon(obj))
    except (ValueError,TypeError,KeyError,Exception) as exc:
        raise Refusal('invalid signature') from exc

def bootstrap(path,pin,initial_tip='GENESIS'):
    """Pin enrollment once; refuse replacement of an existing genesis pin."""
    if not isinstance(pin,dict) or set(pin)!={'A','B'} or pin['A']==pin['B']:
        raise Refusal('distinct pinned domain keys required')
    for key in pin.values():
        if not isinstance(key,str) or len(key)!=64:
            raise Refusal('invalid key pin')
    db=sqlite3.connect(path)
    try:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS meta (slot INTEGER PRIMARY KEY CHECK(slot=1),pin TEXT NOT NULL, epoch INTEGER NOT NULL,tip TEXT NOT NULL,highwater INTEGER NOT NULL, phase INTEGER NOT NULL,keys TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS nonces (nonce TEXT PRIMARY KEY, epoch INTEGER NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS receipts (epoch INTEGER PRIMARY KEY, digest TEXT NOT NULL, predecessor TEXT NOT NULL, receipt TEXT NOT NULL)')
        row=db.execute('SELECT pin FROM meta WHERE slot=1').fetchone()
        if row is None:
            db.execute('INSERT INTO meta VALUES(1,?,0,?,0,0,?)',(digest(pin),initial_tip,canon(pin).decode()))
        elif row[0]!=digest(pin):
            raise Refusal('genesis pin substitution')
        db.commit()
    finally:
        db.close()

def state(path,pin):
    with closing(sqlite3.connect(path)) as db:
        r=db.execute('SELECT pin,epoch,tip,highwater,phase,keys FROM meta WHERE slot=1').fetchone()
        if r is None or r[0]!=digest(pin):raise Refusal('pinned genesis mismatch')
        return {'epoch':r[1],'tip':r[2],'highwater':r[3],'phase':r[4],'keys':json.loads(r[5])}

def make_transition(old_keys,new_keys,old_state,nonce,phase):
    """Each old and new domain key signs the same epoch-bound claim."""
    claim={'protocol':'SELF-BOUND-056/josephson-phase-v1', 'epoch':old_state['epoch']+1,
           'predecessor':old_state['tip'],'highwater':old_state['highwater']+1,
           'nonce':nonce,'phase_tick':phase,'new_keys':{d:pub(new_keys[d]) for d in ('A','B')}}
    return {'claim':claim,'signatures':{
        d:{'old':sign(old_keys[d],claim),'new':sign(new_keys[d],claim)} for d in ('A','B')}}

def validate(current,transition,unused,external_anchor):
    if not isinstance(external_anchor,dict) or set(external_anchor)!={'epoch','tip','highwater'}:
        raise Refusal('external anchor schema')
    if any(current[k]!=external_anchor[k] for k in external_anchor):
        return 'HOLD_ANCHOR'
    if not isinstance(transition,dict) or set(transition)!={'claim','signatures'}:
        raise Refusal('transition schema')
    c=transition['claim'];sig=transition['signatures']
    if not isinstance(c,dict) or set(c)!={'protocol','epoch','predecessor','highwater','nonce','phase_tick','new_keys'}:
        raise Refusal('claim schema')
    if c['protocol']!='SELF-BOUND-056/josephson-phase-v1' or type(c['epoch']) is not int or c['epoch']!=current['epoch']+1:
        raise Refusal('epoch rejected')
    if c['predecessor']!=current['tip'] or type(c['highwater']) is not int or c['highwater']!=current['highwater']+1:
        raise Refusal('stale tip or highwater')
    if type(c['phase_tick']) is not int or not 0<=c['phase_tick']<360:
        raise Refusal('phase bounds')
    if not isinstance(c['nonce'],str) or not c['nonce'] or c['nonce'] in unused:
        raise Refusal('challenge replay')
    if not isinstance(c['new_keys'],dict) or set(c['new_keys'])!={'A','B'} or c['new_keys']['A']==c['new_keys']['B']:
        raise Refusal('new key domains')
    if set(sig)!={'A','B'}:
        raise Refusal('missing domain')
    for d in ('A','B'):
        if set(sig[d])!={'old','new'} or c['new_keys'][d]==current['keys'][d]:
            raise Refusal('invalid key rotation')
        verify(current['keys'][d],c,sig[d]['old'])
        verify(c['new_keys'][d],c,sig[d]['new'])
    return 'QUALIFIED'

def admit(path,pin,candidates,external_anchor,fail_before_commit=False):
    """Atomic admitted successor, replay guard and receipt; conflict is held."""
    if not isinstance(candidates,list) or not candidates:
        return 'HOLD_MISSING'
    db=sqlite3.connect(path,isolation_level=None)
    try:
        db.execute('PRAGMA busy_timeout=2500')
        db.execute('BEGIN IMMEDIATE')
        r=db.execute('SELECT pin,epoch,tip,highwater,phase,keys FROM meta WHERE slot=1').fetchone()
        if r is None or r[0]!=digest(pin):raise Refusal('genesis pin mismatch')
        current={'epoch':r[1],'tip':r[2],'highwater':r[3],'phase':r[4],'keys':json.loads(r[5])}
        used={x[0] for x in db.execute('SELECT nonce FROM nonces')}
        if any(current[k]!=external_anchor.get(k) for k in ('epoch','tip','highwater')):
            db.rollback();return 'HOLD_ANCHOR'
        valid=[]
        for candidate in candidates:
            result=validate(current,candidate,used,external_anchor)
            if result!='QUALIFIED':db.rollback();return result
            valid.append(candidate)
        if len(valid)>1:
            db.rollback();return 'HOLD_CONFLICT'
        t=valid[0];c=t['claim'];dg=digest(t)
        db.execute('INSERT INTO nonces VALUES(?,?)',(c['nonce'],c['epoch']))
        db.execute('INSERT INTO receipts VALUES(?,?,?,?)',(c['epoch'],dg,current['tip'],canon(t).decode()))
        db.execute('UPDATE meta SET epoch=?,tip=?,highwater=?,phase=?,keys=? WHERE slot=1',
                   (c['epoch'],dg,c['highwater'],c['phase_tick'],canon(c['new_keys']).decode()))
        if fail_before_commit:raise RuntimeError('injected precommit interruption')
        db.commit()
        return 'COMMITTED'
    except Exception:
        db.rollback();raise
    finally:
        db.close()

def audit(path,pin,expected=None):
    current=state(path,pin)
    with closing(sqlite3.connect(path)) as db:
        receipts=db.execute('SELECT epoch,digest,predecessor,receipt FROM receipts ORDER BY epoch').fetchall()
        nonce_rows=db.execute('SELECT nonce,epoch FROM nonces ORDER BY epoch').fetchall()
    if len(receipts)!=current['epoch'] or len(nonce_rows)!=current['epoch'] or current['highwater']!=current['epoch']:
        raise Refusal('truncated or inconsistent history')
    prev='GENESIS';used=set();keys=pin
    for epoch,dg,predecessor,receipt in receipts:
        t=json.loads(receipt);c=t['claim']
        if epoch!=c['epoch'] or c['highwater']!=epoch or predecessor!=prev or c['predecessor']!=prev or dg!=digest(t):
            raise Refusal('receipt chain mismatch')
        if c['nonce'] in used or (c['nonce'],epoch) not in nonce_rows:
            raise Refusal('nonce mismatch')
        for d in ('A','B'):
            verify(keys[d],c,t['signatures'][d]['old'])
            verify(c['new_keys'][d],c,t['signatures'][d]['new'])
        used.add(c['nonce']);keys=c['new_keys'];prev=dg
    if current['tip']!=prev or current['keys']!=keys:
        raise Refusal('terminal state mismatch')
    if expected is not None and any(current[k]!=expected[k] for k in ('epoch','tip','highwater')):
        return 'HOLD_EXTERNAL_PIN'
    return 'MATCH'

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=os.path.join(self.temp.name,'witness.sqlite')
        self.old={d:Ed25519PrivateKey.generate() for d in ('A','B')}
        self.new={d:Ed25519PrivateKey.generate() for d in ('A','B')}
        self.pin={d:pub(self.old[d]) for d in ('A','B')}
        bootstrap(self.path,self.pin)
        self.cur=state(self.path,self.pin)
        self.anchor={k:self.cur[k] for k in ('epoch','tip','highwater')}
        self.t=make_transition(self.old,self.new,self.cur,'challenge-1',90)
    def admit(self,candidates=None,anchor=None,fail=False):
        return admit(self.path,self.pin,[self.t] if candidates is None else candidates,self.anchor if anchor is None else anchor,fail)
    def test_commit(self):
        self.assertEqual(self.admit(),'COMMITTED');self.assertEqual(audit(self.path,self.pin),'MATCH')
    def test_reopen(self):
        self.admit();self.assertEqual(state(self.path,self.pin)['phase'],90)
    def test_two_epochs(self):
        self.admit();current=state(self.path,self.pin)
        second={d:Ed25519PrivateKey.generate() for d in ('A','B')}
        t2=make_transition(self.new,second,current,'challenge-2',180)
        self.assertEqual(admit(self.path,self.pin,[t2],{k:current[k] for k in ('epoch','tip','highwater')}),'COMMITTED')
        self.assertEqual(audit(self.path,self.pin),'MATCH')
    def test_stale_anchor_holds(self):
        self.assertEqual(self.admit(anchor={'epoch':0,'tip':'WRONG','highwater':0}),'HOLD_ANCHOR')
    def test_missing_holds(self):self.assertEqual(self.admit(candidates=[]),'HOLD_MISSING')
    def test_competing_holds_no_consumption(self):
        other={d:Ed25519PrivateKey.generate() for d in ('A','B')}
        t2=make_transition(self.old,other,self.cur,'challenge-2',45)
        self.assertEqual(self.admit(candidates=[self.t,t2]),'HOLD_CONFLICT')
        self.assertEqual(state(self.path,self.pin)['epoch'],0)
    def test_invalid_old_signature(self):
        t=copy.deepcopy(self.t);t['signatures']['A']['old']=t['signatures']['A']['new']
        with self.assertRaises(Refusal):self.admit([t])
    def test_invalid_new_signature(self):
        t=copy.deepcopy(self.t);t['signatures']['B']['new']='00'
        with self.assertRaises(Refusal):self.admit([t])
    def test_missing_domain(self):
        t=copy.deepcopy(self.t);del t['signatures']['B']
        with self.assertRaises(Refusal):self.admit([t])
    def test_lower_highwater(self):
        t=copy.deepcopy(self.t);t['claim']['highwater']=0
        with self.assertRaises(Refusal):self.admit([t])
    def test_skipped_epoch(self):
        t=copy.deepcopy(self.t);t['claim']['epoch']=8
        with self.assertRaises(Refusal):self.admit([t])
    def test_out_of_range_phase(self):
        t=copy.deepcopy(self.t);t['claim']['phase_tick']=360
        with self.assertRaises(Refusal):self.admit([t])
    def test_precommit_rollback(self):
        with self.assertRaises(RuntimeError):self.admit(fail=True)
        self.assertEqual(state(self.path,self.pin)['epoch'],0)
        self.assertEqual(audit(self.path,self.pin),'MATCH')
    def test_challenge_replay(self):
        self.admit();cur=state(self.path,self.pin)
        another={d:Ed25519PrivateKey.generate() for d in ('A','B')}
        again=make_transition(self.new,another,cur,'challenge-1',15)
        with self.assertRaises(Refusal):
            admit(self.path,self.pin,[again],{k:cur[k] for k in ('epoch','tip','highwater')})
    def test_substituted_genesis(self):
        fake={d:pub(Ed25519PrivateKey.generate()) for d in ('A','B')}
        with self.assertRaises(Refusal):bootstrap(self.path,fake)
    def test_receipt_truncation(self):
        self.admit()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('DELETE FROM receipts');db.commit()
        with self.assertRaises(Refusal):audit(self.path,self.pin)
    def test_receipt_tampering(self):
        self.admit()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE receipts SET digest='bad'");db.commit()
        with self.assertRaises(Refusal):audit(self.path,self.pin)
    def test_external_pin(self):
        self.admit();self.assertEqual(audit(self.path,self.pin,expected=self.anchor),'HOLD_EXTERNAL_PIN')
    def test_phase_is_data_not_physics(self):
        self.assertEqual(self.t['claim']['phase_tick'],90)
        self.assertNotIn('current_amperes',self.t['claim'])

if __name__=='__main__':unittest.main()