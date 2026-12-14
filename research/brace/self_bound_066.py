"""SELF-BOUND-066 — Josephson bifurcation bridge, local signed SQLite receipt model.

Synthetic test keys only. Phase agreement does not confer historical authority.
Run: python -W error::ResourceWarning -m unittest self_bound_066.py -v
"""
import copy
from contextlib import closing
import hashlib
import json
import math
import os
import sqlite3
import tempfile
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

PROTOCOL='SELF-BOUND-066/observation-v1'
GENESIS='0'*64
class Refusal(ValueError): pass

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')

def sha(b):return hashlib.sha256(b).hexdigest()

def pub(k):return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def observation(k,domain,tip,highwater,epoch,phase,critical,original):
    p={'protocol':PROTOCOL,'domain':domain,'tip':tip,'highwater':highwater,'epoch':epoch,
       'phase':phase,'critical':critical,'source_digest':sha(original)}
    return {'payload':p,'signature':k.sign(canonical(p)).hex()}

def verify(record,keys,original):
    if not isinstance(record,dict) or set(record)!={'payload','signature'}:raise Refusal('record shape')
    p=record['payload']
    fields={'protocol','domain','tip','highwater','epoch','phase','critical','source_digest'}
    if not isinstance(p,dict) or set(p)!=fields or p['protocol']!=PROTOCOL:raise Refusal('payload shape')
    if p['domain'] not in keys or not isinstance(p['domain'],str):raise Refusal('unenrolled domain')
    if not isinstance(p['tip'],str) or not p['tip']:raise Refusal('invalid tip')
    if type(p['highwater']) is not int or p['highwater']<0 or type(p['epoch']) is not int or p['epoch']<0:raise Refusal('invalid clock')
    if type(p['phase']) not in (float,int) or type(p['critical']) not in (float,int) or not math.isfinite(p['phase']) or not math.isfinite(p['critical']) or p['critical']<=0:raise Refusal('invalid phase/current')
    if p['source_digest']!=sha(original):raise Refusal('altered source')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(keys[p['domain']])).verify(bytes.fromhex(record['signature']),canonical(p))
    except Exception as e:raise Refusal('invalid signature') from e
    return p['critical']*math.sin(p['phase'])

class Ledger:
    def __init__(self,path,keys,original):
        self.path=path;self.keys=keys;self.original=original
        with closing(sqlite3.connect(path)) as conn, conn as db:
            db.execute('CREATE TABLE IF NOT EXISTS receipts (seq INTEGER PRIMARY KEY, domain TEXT NOT NULL, record BLOB NOT NULL, prev TEXT NOT NULL, tip TEXT NOT NULL UNIQUE, UNIQUE(domain,record))')
    def append(self,record):
        verify(record,self.keys,self.original)
        raw=canonical(record)
        with closing(sqlite3.connect(self.path)) as conn, conn as db:
            db.execute('BEGIN IMMEDIATE')
            last=db.execute('SELECT seq,tip FROM receipts ORDER BY seq DESC LIMIT 1').fetchone()
            seq=last[0]+1 if last else 1
            prev=last[1] if last else GENESIS
            tip=sha(bytes.fromhex(prev)+b'\x00'+raw)
            try:db.execute('INSERT INTO receipts VALUES (?,?,?,?,?)',(seq,record['payload']['domain'],raw,prev,tip))
            except sqlite3.IntegrityError as e:raise Refusal('replayed receipt') from e
        return tip
    def audit(self,external_pin=None):
        with closing(sqlite3.connect(self.path)) as conn, conn as db:
            rows=db.execute('SELECT seq,domain,record,prev,tip FROM receipts ORDER BY seq').fetchall()
        chain=GENESIS;claims=[];seen=set()
        for expected,(seq,domain,raw,prev,tip) in enumerate(rows,1):
            if seq!=expected or prev!=chain or sha(bytes.fromhex(chain)+b'\x00'+raw)!=tip:raise Refusal('broken receipt chain')
            try:record=json.loads(raw)
            except (TypeError,ValueError) as e:raise Refusal('malformed record') from e
            verify(record,self.keys,self.original)
            if domain!=record['payload']['domain']:raise Refusal('domain mutation')
            if raw!=canonical(record):raise Refusal('noncanonical record')
            if (domain,raw) in seen:raise Refusal('duplicated receipt')
            seen.add((domain,raw));claims.append(record['payload']);chain=tip
        if external_pin is not None:
            if type(external_pin) is not dict or set(external_pin)!={'count','tip'}:raise Refusal('invalid external pin')
            if external_pin!={'count':len(rows),'tip':chain}:return {'decision':'HOLD_PIN_MISMATCH','claims':claims,'count':len(rows),'tip':chain}
        latest={}
        for p in claims:latest[p['domain']]=p
        if len(latest)<2:return {'decision':'HOLD_MISSING_WITNESS','claims':claims,'count':len(rows),'tip':chain}
        hist={(p['tip'],p['highwater'],p['epoch'],p['source_digest']) for p in latest.values()}
        return {'decision':'HOLD_CONFLICT' if len(hist)>1 else 'MATCH_SIGNED_HISTORY',
                'claims':claims,'count':len(rows),'tip':chain,'independence':'NOT ESTABLISHED'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=os.path.join(self.temp.name,'ledger.sqlite')
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.registry={f'domain-{i}':pub(k) for i,k in enumerate(self.keys)}
        self.original=b'synthetic original source; historical identity remains pinned'
        self.ledger=Ledger(self.path,self.registry,self.original)
        self.a=observation(self.keys[0],'domain-0','tip-7',7,2,0.0,3.0,self.original)
        self.b=observation(self.keys[1],'domain-1','tip-7',7,2,math.pi/2,3.0,self.original)
    def tearDown(self):self.temp.cleanup()
    def add(self):self.ledger.append(self.a);self.ledger.append(self.b)
    def test_reconcile_different_phases(self):self.add();self.assertEqual(self.ledger.audit()['decision'],'MATCH_SIGNED_HISTORY')
    def test_josephson_currents(self):self.assertAlmostEqual(verify(self.b,self.registry,self.original),3.0)
    def test_pi_current_zero(self):
        c=observation(self.keys[0],'domain-0','tip-7',7,2,math.pi,3.0,self.original)
        self.assertAlmostEqual(verify(c,self.registry,self.original),0,places=12)
    def test_conflicting_tip_retained(self):
        self.ledger.append(self.a);c=observation(self.keys[1],'domain-1','fork',7,2,0.0,3.0,self.original);self.ledger.append(c)
        result=self.ledger.audit();self.assertEqual((result['decision'],result['count']),('HOLD_CONFLICT',2))
    def test_conflicting_highwater(self):
        self.ledger.append(self.a);self.ledger.append(observation(self.keys[1],'domain-1','tip-7',9,2,0,3,self.original))
        self.assertEqual(self.ledger.audit()['decision'],'HOLD_CONFLICT')
    def test_missing_witness(self):self.ledger.append(self.a);self.assertEqual(self.ledger.audit()['decision'],'HOLD_MISSING_WITNESS')
    def test_replayed_receipt(self):
        self.ledger.append(self.a)
        with self.assertRaises(Refusal):self.ledger.append(self.a)
    def test_reopen_persistence(self):
        self.add();new=Ledger(self.path,self.registry,self.original);self.assertEqual(new.audit()['decision'],'MATCH_SIGNED_HISTORY')
    def test_pin_matches(self):
        self.add();r=self.ledger.audit();self.assertEqual(self.ledger.audit({'count':2,'tip':r['tip']})['decision'],'MATCH_SIGNED_HISTORY')
    def test_pin_detects_truncation(self):
        self.add();r=self.ledger.audit()
        with closing(sqlite3.connect(self.path)) as conn, conn as db:db.execute('DELETE FROM receipts WHERE seq=2')
        self.assertEqual(self.ledger.audit({'count':2,'tip':r['tip']})['decision'],'HOLD_PIN_MISMATCH')
    def test_altered_record_chain(self):
        self.add()
        with closing(sqlite3.connect(self.path)) as conn, conn as db:db.execute('UPDATE receipts SET record=? WHERE seq=1',(b'{}',))
        with self.assertRaises(Refusal):self.ledger.audit()
    def test_forged_signature(self):
        c=copy.deepcopy(self.a);c['signature']='00'
        with self.assertRaises(Refusal):self.ledger.append(c)
    def test_substituted_key(self):
        keys=dict(self.registry);keys['domain-0']=pub(self.keys[1])
        with self.assertRaises(Refusal):verify(self.a,keys,self.original)
    def test_changed_original(self):
        with self.assertRaises(Refusal):verify(self.a,self.registry,b'changed')
    def test_negative_critical(self):
        with self.assertRaises(Refusal):verify({'payload':dict(self.a['payload'],critical=-1),'signature':self.a['signature']},self.registry,self.original)
    def test_nonfinite_phase(self):
        with self.assertRaises(Refusal):verify({'payload':dict(self.a['payload'],phase=float('nan')),'signature':self.a['signature']},self.registry,self.original)
    def test_negative_highwater(self):
        with self.assertRaises(Refusal):verify({'payload':dict(self.a['payload'],highwater=-1),'signature':self.a['signature']},self.registry,self.original)
    def test_unknown_domain(self):
        with self.assertRaises(Refusal):verify({'payload':dict(self.a['payload'],domain='stranger'),'signature':self.a['signature']},self.registry,self.original)
    def test_phase_same_history_conflict(self):
        self.ledger.append(self.a);c=observation(self.keys[1],'domain-1','fork',7,2,0.0,3.0,self.original);self.ledger.append(c)
        self.assertEqual(self.ledger.audit()['decision'],'HOLD_CONFLICT')
    def test_observation_unchanged(self):
        original=copy.deepcopy(self.a);self.add();self.ledger.audit();self.assertEqual(self.a,original)

if __name__=='__main__':unittest.main()