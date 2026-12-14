"""SELF-BOUND-065: signed Julia bifurcation observations in a retained SQLite chain.

Only synthetic signing domains; no real external custody or physical crash certification.
Run: python -W error::ResourceWarning -m unittest self_bound_065.py -v
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

PROTOCOL = 'SELF-BOUND-065/julia-bifurcation-v1'
ZERO = '0' * 64
class Refusal(ValueError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def julia(c_real, c_imag, start_real, start_imag, limit=128):
    values = (c_real, c_imag, start_real, start_imag)
    if any(type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 4 for x in values):
        raise Refusal('invalid Julia parameter')
    if type(limit) is not int or not 1 <= limit <= 512:
        raise Refusal('invalid iteration bound')
    z = complex(start_real, start_imag)
    c = complex(c_real, c_imag)
    for i in range(limit):
        z = z*z+c
        if abs(z)>2:
            return i+1
    return limit

def observation(key, domain, tip, highwater, epoch, original, seed):
    if type(highwater) is not int or highwater < 0 or type(epoch) is not int or epoch < 0:
        raise Refusal('invalid clock')
    if len(seed)!=4:
        raise Refusal('invalid seed')
    iteration = julia(*seed)
    payload = {'protocol': PROTOCOL, 'identity':'SELF', 'domain':domain, 'tip':tip,
               'highwater':highwater, 'epoch':epoch, 'source_digest':sha(original),
               'julia_seed':list(seed), 'escape_iteration':iteration}
    return {'payload':payload, 'signature': key.sign(canonical(payload)).hex()}

def verify(record, pins, original):
    if not isinstance(record, dict) or set(record)!={'payload','signature'}:
        raise Refusal('record schema')
    p=record['payload']
    keys={'protocol','identity','domain','tip','highwater','epoch','source_digest','julia_seed','escape_iteration'}
    if not isinstance(p,dict) or set(p)!=keys or p['protocol']!=PROTOCOL or p['identity']!='SELF':
        raise Refusal('payload schema')
    domain=p['domain']
    if type(domain) is not str or domain not in pins or type(p['tip']) is not str or not p['tip']:
        raise Refusal('unenrolled domain or tip')
    if type(p['highwater']) is not int or p['highwater'] < 0 or type(p['epoch']) is not int or p['epoch'] < 0:
        raise Refusal('clock schema')
    if p['source_digest'] != sha(original):
        raise Refusal('original source mismatch')
    if type(p['julia_seed']) is not list or len(p['julia_seed'])!=4 or type(p['escape_iteration']) is not int:
        raise Refusal('Julia schema')
    if julia(*p['julia_seed']) != p['escape_iteration']:
        raise Refusal('Julia evidence mismatch')
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pins[domain])).verify(
            bytes.fromhex(record['signature']),canonical(p))
    except Exception as ex:
        raise Refusal('signature invalid') from ex
    return p

class Ledger:
    def __init__(self, path, pinned_genesis):
        self.path = str(path)
        self.pinned_genesis = pinned_genesis
        db=self.connect()
        try:
            db.execute('CREATE TABLE IF NOT EXISTS observations (seq INTEGER PRIMARY KEY, '
                       'receipt TEXT UNIQUE NOT NULL, prev TEXT NOT NULL, '
                       'entry TEXT NOT NULL, hash TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
            row=db.execute('SELECT value FROM metadata WHERE name=?',('genesis',)).fetchone()
            if row is None:
                db.execute('INSERT INTO metadata VALUES (?,?)',('genesis',pinned_genesis))
            elif row[0]!=pinned_genesis:
                raise Refusal('genesis pin mismatch')
            db.commit()
        finally:
            db.close()
    def connect(self):
        db=sqlite3.connect(self.path,timeout=2)
        db.execute('PRAGMA busy_timeout=2000')
        db.execute('PRAGMA synchronous=FULL')
        return db
    def append(self, record, pins, original):
        verify(record,pins,original)
        entry=canonical(record).decode('utf-8')
        receipt=sha(entry.encode())
        db=self.connect()
        try:
            db.execute('BEGIN IMMEDIATE')
            rows=db.execute('SELECT seq,hash FROM observations ORDER BY seq DESC LIMIT 1').fetchone()
            n=1 if rows is None else rows[0]+1
            prev=ZERO if rows is None else rows[1]
            step=sha(prev.encode()+b'\x00'+entry.encode())
            db.execute('INSERT INTO observations VALUES (?,?,?,?,?)',(n,receipt,prev,entry,step))
            db.commit()
            return {'count':n,'tip':step}
        except sqlite3.IntegrityError as ex:
            db.rollback();raise Refusal('duplicate receipt') from ex
        except Exception:
            db.rollback();raise
        finally:
            db.close()
    def audit(self, pins, original, expected=None):
        db=self.connect()
        try:
            genesis=db.execute('SELECT value FROM metadata WHERE name=?',('genesis',)).fetchone()
            if genesis is None or genesis[0]!=self.pinned_genesis:
                raise Refusal('genesis mismatch')
            rows=db.execute('SELECT seq,receipt,prev,entry,hash FROM observations ORDER BY seq').fetchall()
        finally:
            db.close()
        prev=ZERO;claims=[];seen_receipts=set()
        for index,(seq,receipt,parent,entry,chain) in enumerate(rows,1):
            if seq!=index or parent!=prev or receipt!=sha(entry.encode()) or chain!=sha(prev.encode()+b'\x00'+entry.encode()):
                raise Refusal('broken retained chain')
            if receipt in seen_receipts:
                raise Refusal('duplicate retained receipt')
            seen_receipts.add(receipt)
            try:
                record=json.loads(entry)
            except ValueError as ex:
                raise Refusal('invalid retained JSON') from ex
            verify(record,pins,original)
            claims.append(record['payload'])
            prev=chain
        state={'count':len(rows),'tip':prev}
        if expected is not None and expected!=state:
            return {'decision':'HOLD_PIN_MISMATCH','state':state,'claims':claims}
        # Latest valid statement per enrolled domain, in retained order.
        latest={p['domain']:p for p in claims}
        if len(latest)<2:
            decision='HOLD_MISSING_WITNESS'
        elif len({(v['tip'],v['highwater'],v['epoch'],v['source_digest']) for v in latest.values()})>1:
            decision='HOLD_CONFLICT'
        else:
            decision='MATCH_SIGNED_HISTORY'
        return {'decision':decision,'state':state,'claims':claims,'latest':latest,
                'independent_operators':'UNVERIFIED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'ledger.sqlite'
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.pins={'A':pub(self.keys[0]), 'B':pub(self.keys[1])}
        self.original=b'synthetic original immutable source'
        self.genesis=sha(b'trusted genesis fixture')
        self.ledger=Ledger(self.path,self.genesis)
        self.a=observation(self.keys[0],'A','tip-7',7,3,self.original,(-.74543,.11301,0.,0.))
        self.b=observation(self.keys[1],'B','tip-7',7,3,self.original,(-.74543,.11301,.12,0.))
    def tearDown(self):
        self.tmp.cleanup()
    def fill(self):
        self.ledger.append(self.a,self.pins,self.original)
        return self.ledger.append(self.b,self.pins,self.original)
    def test_matching_history_different_trajectories(self):
        self.fill();self.assertEqual(self.ledger.audit(self.pins,self.original)['decision'],'MATCH_SIGNED_HISTORY')
    def test_conflicting_tip_preserved(self):
        other=observation(self.keys[1],'B','fork',7,3,self.original,(-.74543,.11301,.12,0.))
        self.ledger.append(self.a,self.pins,self.original);self.ledger.append(other,self.pins,self.original)
        self.assertEqual(self.ledger.audit(self.pins,self.original)['decision'],'HOLD_CONFLICT')
    def test_conflicting_highwater_preserved(self):
        b=observation(self.keys[1],'B','tip-7',8,3,self.original,(-.74543,.11301,0.,0.))
        self.ledger.append(self.a,self.pins,self.original);self.ledger.append(b,self.pins,self.original)
        self.assertEqual(self.ledger.audit(self.pins,self.original)['decision'],'HOLD_CONFLICT')
    def test_reopen_conflict(self):
        b=observation(self.keys[1],'B','fork',7,3,self.original,(-.74543,.11301,0.,0.))
        self.ledger.append(self.a,self.pins,self.original);self.ledger.append(b,self.pins,self.original)
        recovered=Ledger(self.path,self.genesis)
        self.assertEqual(recovered.audit(self.pins,self.original)['decision'],'HOLD_CONFLICT')
    def test_missing_witness_holds(self):
        self.ledger.append(self.a,self.pins,self.original)
        self.assertEqual(self.ledger.audit(self.pins,self.original)['decision'],'HOLD_MISSING_WITNESS')
    def test_duplicate_rejected_without_append(self):
        self.ledger.append(self.a,self.pins,self.original)
        with self.assertRaises(Refusal):self.ledger.append(self.a,self.pins,self.original)
        self.assertEqual(self.ledger.audit(self.pins,self.original)['state']['count'],1)
    def test_wrong_original_rejected(self):
        with self.assertRaises(Refusal):self.ledger.append(self.a,self.pins,b'wrong')
    def test_substituted_key_rejected(self):
        pins=dict(self.pins);pins['A']=self.pins['B']
        with self.assertRaises(Refusal):self.ledger.append(self.a,pins,self.original)
    def test_modified_signature_rejected(self):
        a=copy.deepcopy(self.a);a['signature']='00'
        with self.assertRaises(Refusal):self.ledger.append(a,self.pins,self.original)
    def test_modified_julia_evidence_rejected(self):
        a=copy.deepcopy(self.a);a['payload']['escape_iteration']+=1
        with self.assertRaises(Refusal):self.ledger.append(a,self.pins,self.original)
    def test_nonfinite_seed_rejected(self):
        with self.assertRaises(Refusal):julia(float('nan'),0,0,0)
    def test_unbounded_iteration_rejected(self):
        with self.assertRaises(Refusal):julia(0,0,0,0,100000)
    def test_genesis_substitution_rejected(self):
        self.fill()
        with self.assertRaises(Refusal):Ledger(self.path,sha(b'fake'))
    def test_removed_tail_detected_by_external_pin(self):
        anchor=self.fill()
        db=self.ledger.connect()
        try:
            db.execute('DELETE FROM observations WHERE seq=2');db.commit()
        finally:db.close()
        self.assertEqual(self.ledger.audit(self.pins,self.original,anchor)['decision'],'HOLD_PIN_MISMATCH')
    def test_changed_chain_detected(self):
        self.fill()
        db=self.ledger.connect()
        try:
            db.execute('UPDATE observations SET hash=? WHERE seq=1',('f'*64,));db.commit()
        finally:db.close()
        with self.assertRaises(Refusal):self.ledger.audit(self.pins,self.original)
    def test_changed_payload_detected(self):
        self.fill()
        db=self.ledger.connect()
        try:
            db.execute('UPDATE observations SET entry=? WHERE seq=1',('{}',));db.commit()
        finally:db.close()
        with self.assertRaises(Refusal):self.ledger.audit(self.pins,self.original)
    def test_unverified_operator_independence_not_promoted(self):
        self.fill();r=self.ledger.audit(self.pins,self.original)
        self.assertEqual((r['independent_operators'],r['external_finality']),('UNVERIFIED','HOLD'))
    def test_deterministic_julia(self):
        self.assertEqual(julia(-.74543,.11301,0.,0.),julia(-.74543,.11301,0.,0.))
    def test_recovered_tip_unchanged(self):
        anchor=self.fill();again=Ledger(self.path,self.genesis)
        self.assertEqual(again.audit(self.pins,self.original,anchor)['state'],anchor)
    def test_unenrolled_domain_rejected(self):
        other=observation(self.keys[0],'C','tip-7',7,3,self.original,(-.7,.2,0,0))
        with self.assertRaises(Refusal):self.ledger.append(other,self.pins,self.original)

if __name__=='__main__':unittest.main()