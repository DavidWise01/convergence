"""SELF-BOUND-064 — Mandelbrot recursive anchor qualification.

Synthetic two-key witness and pinned anchor demonstration. Fractal repetitions
never count as new witnesses or custody admissions. No independent custody.
Run: python -W error::ResourceWarning -m unittest self_bound_064.py -v
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canon(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (TypeError, ValueError) as exc:
        raise Refusal('noncanonical data') from exc

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def finite_pair(pair):
    if not isinstance(pair, (tuple,list)) or len(pair)!=2 or any(type(x) not in (float,int) or not math.isfinite(x) for x in pair):
        raise Refusal('invalid complex coordinate')
    return complex(pair[0],pair[1])

def mandelbrot(c, max_iter=160, bailout=2.0):
    """Bounded escape-time iteration; returns immutable computation fingerprint."""
    z0=finite_pair(c)
    if type(max_iter) is not int or not 1 <= max_iter <= 1024:
        raise Refusal('iteration limit')
    if type(bailout) not in (float,int) or not math.isfinite(bailout) or bailout < 2 or bailout>100:
        raise Refusal('invalid bailout')
    z=0j
    escape=max_iter
    for n in range(max_iter):
        z=z*z+z0
        if not math.isfinite(z.real) or not math.isfinite(z.imag):
            escape=n+1
            break
        if abs(z)>bailout:
            escape=n+1
            break
    return {'c':[float(z0.real),float(z0.imag)],'max_iter':max_iter,'bailout':float(bailout),'escape':escape}

def seal(key, anchor, origin_digest, computation):
    payload={'protocol':'SELF-BOUND-064/1','identity':anchor['identity'],
             'tip':anchor['tip'],'highwater':anchor['highwater'],
             'epoch':anchor['epoch'],'source_digest':origin_digest,
             'computation_digest':digest(canon(computation))}
    return {'payload':payload,'signature':key.sign(canon(payload)).hex()}

def valid_anchor(anchor):
    if not isinstance(anchor,dict) or set(anchor) != {'identity','tip','highwater','epoch'}:
        raise Refusal('anchor schema')
    if not isinstance(anchor['identity'],str) or not anchor['identity'] or not isinstance(anchor['tip'],str) or not anchor['tip']:
        raise Refusal('anchor identity')
    if type(anchor['highwater']) is not int or anchor['highwater'] < 0 or type(anchor['epoch']) is not int or anchor['epoch'] < 0:
        raise Refusal('anchor ordinal')

def verify(records, pins, source, anchor, computation, repetitions=1):
    """No mutation; signed claims determine authority, not repeated work."""
    valid_anchor(anchor)
    if type(repetitions) is not int or repetitions < 1 or repetitions>1_000_000:
        raise Refusal('invalid repetition bound')
    if not isinstance(source, bytes) or not source:
        raise Refusal('source must be original nonempty bytes')
    if not isinstance(computation,dict) or computation != mandelbrot(computation.get('c'),computation.get('max_iter'),computation.get('bailout')):
        raise Refusal('invalid computation fingerprint')
    if not isinstance(pins,dict) or len(pins)<2 or len(set(pins.values()))!=len(pins):
        raise Refusal('insufficient or duplicated enrolled keys')
    if not isinstance(records,list):
        raise Refusal('record shape')
    if not records:
        return {'decision':'HOLD_MISSING_WITNESS','distinct_signers':0,'repetitions':repetitions,'claims':[]}
    seen=set(); claims=[]
    for record in records:
        if not isinstance(record,dict) or set(record) != {'domain','payload','signature'}:
            raise Refusal('signed record shape')
        domain=record['domain']
        if not isinstance(domain,str) or domain not in pins or domain in seen:
            raise Refusal('unknown or duplicated witness')
        seen.add(domain)
        p=record['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','identity','tip','highwater','epoch','source_digest','computation_digest'}:
            raise Refusal('signed payload shape')
        if p['protocol']!='SELF-BOUND-064/1' or type(p['highwater']) is not int or type(p['epoch']) is not int or p['highwater']<0 or p['epoch']<0:
            raise Refusal('signed payload value')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pins[domain])).verify(bytes.fromhex(record['signature']),canon(p))
        except Exception as exc:
            raise Refusal('invalid witness signature') from exc
        if p['source_digest'] != digest(source):
            raise Refusal('original source mismatch')
        if p['computation_digest'] != digest(canon(computation)):
            raise Refusal('computation fingerprint mismatch')
        claims.append({'domain':domain,'identity':p['identity'],'tip':p['tip'],
                       'highwater':p['highwater'],'epoch':p['epoch'],
                       'receipt_digest':digest(canon(record))})
    if len(seen)<2:
        return {'decision':'HOLD_MISSING_WITNESS','distinct_signers':len(seen),'repetitions':repetitions,'claims':claims}
    if len({(x['identity'],x['tip'],x['highwater'],x['epoch']) for x in claims})>1:
        decision='HOLD_CONFLICT'
    elif any(claim[k] != anchor[k] for claim in claims for k in ('identity','tip','highwater','epoch')):
        decision='HOLD_ANCHOR'
    else:
        decision='MATCH_SIGNED_HISTORY'
    return {'decision':decision,'distinct_signers':len(seen),'repetitions':repetitions,
            'claims':claims,'external_finality':'HOLD','operator_independence':'UNVERIFIED'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys={'a':Ed25519PrivateKey.generate(),'b':Ed25519PrivateKey.generate()}
        self.pins={d:pub(k) for d,k in self.keys.items()}
        self.anchor={'identity':'SELF','tip':'ROOT0-9','highwater':9,'epoch':3}
        self.source=b'original synthetic immutable history bytes'
        self.comp=mandelbrot([-0.7435,0.1314],96)
        self.records=[]
        for d,k in self.keys.items():
            s=seal(k,self.anchor,digest(self.source),self.comp)
            self.records.append({'domain':d,**s})
    def run_check(self, **kw):
        return verify(kw.get('records',self.records),kw.get('pins',self.pins),
                      kw.get('source',self.source),kw.get('anchor',self.anchor),
                      kw.get('computation',self.comp),kw.get('repetitions',1))
    def re_sign(self,index,change):
        records=copy.deepcopy(self.records);p=records[index]['payload'];p.update(change)
        records[index]['signature']=self.keys[records[index]['domain']].sign(canon(p)).hex()
        return records
    def test_match(self):self.assertEqual(self.run_check()['decision'],'MATCH_SIGNED_HISTORY')
    def test_repeat_million_not_signers(self):
        r=self.run_check(repetitions=1_000_000);self.assertEqual((r['distinct_signers'],r['repetitions']),(2,1_000_000))
    def test_one_signer_million_holds(self):self.assertEqual(self.run_check(records=self.records[:1],repetitions=1_000_000)['decision'],'HOLD_MISSING_WITNESS')
    def test_no_records_holds(self):self.assertEqual(self.run_check(records=[])['decision'],'HOLD_MISSING_WITNESS')
    def test_different_tip_conflict(self):self.assertEqual(self.run_check(records=self.re_sign(1,{'tip':'FORK'}))['decision'],'HOLD_CONFLICT')
    def test_lower_highwater_conflict(self):self.assertEqual(self.run_check(records=self.re_sign(1,{'highwater':8}))['decision'],'HOLD_CONFLICT')
    def test_higher_highwater_conflict(self):self.assertEqual(self.run_check(records=self.re_sign(1,{'highwater':10}))['decision'],'HOLD_CONFLICT')
    def test_same_stale_anchor(self):
        records=self.re_sign(0,{'tip':'OLD'});p=records[0]['payload'];records[1]['payload']=copy.deepcopy(p);records[1]['signature']=self.keys['b'].sign(canon(p)).hex()
        self.assertEqual(self.run_check(records=records)['decision'],'HOLD_ANCHOR')
    def test_altered_bytes(self):
        with self.assertRaises(Refusal):self.run_check(source=b'changed')
    def test_forged_signature(self):
        records=copy.deepcopy(self.records);records[0]['signature']=records[1]['signature']
        with self.assertRaises(Refusal):self.run_check(records=records)
    def test_substitute_key(self):
        pins=dict(self.pins);pins['a']=pub(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):self.run_check(pins=pins)
    def test_duplicate_domain(self):
        records=copy.deepcopy(self.records);records[1]['domain']='a'
        with self.assertRaises(Refusal):self.run_check(records=records)
    def test_duplicate_pinned_key(self):
        pins={'a':self.pins['a'],'b':self.pins['a']}
        with self.assertRaises(Refusal):self.run_check(pins=pins)
    def test_wrong_computation(self):
        with self.assertRaises(Refusal):self.run_check(computation=mandelbrot([-0.7,0.2],96))
    def test_zero_iterations(self):
        with self.assertRaises(Refusal):mandelbrot([0,0],0)
    def test_nan_coordinate(self):
        with self.assertRaises(Refusal):mandelbrot([float('nan'),0])
    def test_infinite_coordinate(self):
        with self.assertRaises(Refusal):mandelbrot([float('inf'),0])
    def test_repetition_overbound(self):
        with self.assertRaises(Refusal):self.run_check(repetitions=1_000_001)
    def test_deterministic_iteration(self):self.assertEqual(self.comp,mandelbrot([-0.7435,0.1314],96))
    def test_no_mutation(self):
        orig=copy.deepcopy(self.records);self.run_check();self.assertEqual(orig,self.records)

if __name__ == '__main__':
    unittest.main()