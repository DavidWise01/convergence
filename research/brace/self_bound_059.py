"""SELF-BOUND-059: Mandelbrot repeat-count cannot replace independent signed witnesses.

Local synthetic tests only. No external custody or origin independence established.
Run: python -W error::ResourceWarning -m unittest self_bound_059.py -v
"""
import copy
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

class Refusal(ValueError):
    pass

def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def sha(x):
    return hashlib.sha256(x).hexdigest()

def public(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def render_digest(width=32, height=24, iterations=64):
    """Deterministic bounded Mandelbrot escape-time grid, not an authority token."""
    if type(width) is not int or type(height) is not int or type(iterations) is not int or not (1 <= width <= 128 and 1 <= height <= 128 and 1 <= iterations <= 256):
        raise Refusal('bounds')
    grid=bytearray()
    for y in range(height):
        ci=-1.2+2.4*(y+.5)/height
        for x in range(width):
            cr=-2.1+3.2*(x+.5)/width
            zr=zi=0.0
            for n in range(iterations):
                zr,zi=zr*zr-zi*zi+cr,2*zr*zi+ci
                if zr*zr+zi*zi>4.0:
                    break
            else:
                n=iterations
            grid.extend(n.to_bytes(2,'big'))
    return sha(bytes(grid))

def signed_claim(key, domain, history, original, fractal):
    p={'protocol':'SELF-BOUND-059/v1','domain':domain,'identity':history['identity'],
       'tip':history['tip'],'highwater':history['highwater'],'epoch':history['epoch'],
       'source_digest':sha(original),'fractal_digest':fractal}
    return {'payload':p,'signature':key.sign(canon(p)).hex()}

def verify(claims, registry, anchor, original, fractal, repetitions=1):
    """Signature evidence is counted by pinned domain/key, not repeated computations."""
    if type(repetitions) is not int or not 1 <= repetitions <= 1000000:
        raise Refusal('repetition bound')
    if not isinstance(original, bytes) or not isinstance(fractal,str) or len(fractal)!=64:
        raise Refusal('invalid source/fingerprint')
    if not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch'}:
        raise Refusal('bad anchor')
    if not isinstance(registry,dict) or len(registry)<2 or len(set(registry.values()))!=len(registry):
        raise Refusal('independent pinned keys required')
    if not isinstance(claims,list) or len(claims)<2:
        return {'decision':'HOLD_MISSING_WITNESS','count':len(claims) if isinstance(claims,list) else 0}
    seen=set(); verified=[]
    for record in claims:
        if not isinstance(record,dict) or set(record)!={'payload','signature'}:
            raise Refusal('record schema')
        p=record['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','identity','tip','highwater','epoch','source_digest','fractal_digest'}:
            raise Refusal('payload schema')
        domain=p['domain']
        if not isinstance(domain,str) or domain not in registry or domain in seen:
            raise Refusal('unknown or repeated domain')
        seen.add(domain)
        if (p['protocol']!='SELF-BOUND-059/v1' or type(p['highwater']) is not int
            or type(p['epoch']) is not int or p['highwater']<0 or p['epoch']<0
            or not isinstance(p['identity'],str) or not p['identity'] or not isinstance(p['tip'],str)):
            raise Refusal('claim fields')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(registry[domain])).verify(bytes.fromhex(record['signature']),canon(p))
        except (ValueError,TypeError,Exception) as exc:
            raise Refusal('invalid signature') from exc
        if p['source_digest']!=sha(original) or p['fractal_digest']!=fractal:
            raise Refusal('original/fingerprint mismatch')
        verified.append({'domain':domain,'checkpoint':{k:p[k] for k in anchor},'receipt_digest':sha(canon(record))})
    if len(verified)<2:
        return {'decision':'HOLD_MISSING_WITNESS','count':len(verified)}
    distinct={canon(v['checkpoint']) for v in verified}
    if len(distinct)>1:
        return {'decision':'HOLD_CONFLICT','claims':verified,'external_finality':'HOLD'}
    if verified[0]['checkpoint']!=anchor:
        return {'decision':'HOLD_ANCHOR','claims':verified,'external_finality':'HOLD'}
    return {'decision':'MATCHED_SIGNED_HISTORY','claims':verified,'witness_count':len(seen),
            'fractal_repetitions':repetitions,'operator_independence':'NOT ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
        self.registry={f'w{i}':public(k) for i,k in enumerate(self.keys)}
        self.anchor={'identity':'SELF','tip':'retained-59','highwater':59,'epoch':6}
        self.original=b'original synthetic ledger bytes, immutable for these tests'
        self.fractal=render_digest()
        self.claims=[signed_claim(k,f'w{i}',self.anchor,self.original,self.fractal) for i,k in enumerate(self.keys)]
    def run_verify(self,**changes):
        vals=dict(claims=self.claims,registry=self.registry,anchor=self.anchor,original=self.original,fractal=self.fractal)
        vals.update(changes)
        return verify(**vals)
    def test_match(self):self.assertEqual(self.run_verify()['decision'],'MATCHED_SIGNED_HISTORY')
    def test_repeat_does_not_create_witnesses(self):
        self.assertEqual(self.run_verify(repetitions=1000000)['witness_count'],2)
    def test_only_one_witness_holds_despite_repeats(self):
        self.assertEqual(self.run_verify(claims=self.claims[:1],repetitions=1000000)['decision'],'HOLD_MISSING_WITNESS')
    def test_no_witness_holds(self):self.assertEqual(self.run_verify(claims=[])['decision'],'HOLD_MISSING_WITNESS')
    def test_duplicate_witness_rejected(self):
        with self.assertRaises(Refusal):self.run_verify(claims=[self.claims[0]]*2)
    def test_duplicate_key_rejected(self):
        with self.assertRaises(Refusal):self.run_verify(registry={'w0':public(self.keys[0]),'w1':public(self.keys[0])})
    def test_substituted_key_rejected(self):
        bad=dict(self.registry);bad['w0']=public(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):self.run_verify(registry=bad)
    def test_signature_tampering_rejected(self):
        cs=copy.deepcopy(self.claims);cs[0]['signature']='00'
        with self.assertRaises(Refusal):self.run_verify(claims=cs)
    def test_source_change_rejected(self):
        with self.assertRaises(Refusal):self.run_verify(original=b'changed')
    def test_fractal_change_rejected(self):
        with self.assertRaises(Refusal):self.run_verify(fractal='0'*64)
    def test_signed_conflicting_tip_holds(self):
        cs=copy.deepcopy(self.claims);h=dict(self.anchor,tip='alternate')
        cs[1]=signed_claim(self.keys[1],'w1',h,self.original,self.fractal)
        r=self.run_verify(claims=cs)
        self.assertEqual((r['decision'],len(r['claims'])),('HOLD_CONFLICT',2))
    def test_signed_conflicting_highwater_holds(self):
        cs=copy.deepcopy(self.claims);cs[1]=signed_claim(self.keys[1],'w1',dict(self.anchor,highwater=60),self.original,self.fractal)
        self.assertEqual(self.run_verify(claims=cs)['decision'],'HOLD_CONFLICT')
    def test_stale_external_anchor_holds(self):
        self.assertEqual(self.run_verify(anchor=dict(self.anchor,tip='older'))['decision'],'HOLD_ANCHOR')
    def test_malformed_schema_rejected(self):
        cs=copy.deepcopy(self.claims);cs[0]['payload']['unknown']=1
        with self.assertRaises(Refusal):self.run_verify(claims=cs)
    def test_unknown_signer_rejected(self):
        cs=copy.deepcopy(self.claims);cs[0]['payload']['domain']='unknown'
        with self.assertRaises(Refusal):self.run_verify(claims=cs)
    def test_fractal_deterministic(self):self.assertEqual(render_digest(),render_digest())
    def test_fractal_iteration_difference(self):self.assertNotEqual(render_digest(iterations=16),render_digest(iterations=64))
    def test_fractal_bounds(self):
        with self.assertRaises(Refusal):render_digest(width=1000)
    def test_repetition_bounds(self):
        with self.assertRaises(Refusal):self.run_verify(repetitions=0)
    def test_no_input_mutation(self):
        before=copy.deepcopy(self.claims);self.run_verify();self.assertEqual(before,self.claims)

if __name__=='__main__':unittest.main()