"""SELF-BOUND-060: Julia trajectories are not historical signing authority.
Synthetic witness identities and local computation; no external finality.
Run: python -W error::ResourceWarning -m unittest self_bound_060.py -v
"""
import copy
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

PROTOCOL = 'SELF-BOUND-060/julia-v1'
class Refusal(ValueError):
    pass

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def trajectory(z0, c, steps=160):
    """Deterministic bounded Julia escape trajectory, sampled as (iteration, magnitude)."""
    if (type(steps) is not int or not 1 <= steps <= 512 or not isinstance(z0, complex)
        or not isinstance(c, complex) or not all(map(math.isfinite,(z0.real,z0.imag,c.real,c.imag)))):
        raise Refusal('invalid Julia parameters')
    z=z0; out=[]
    for i in range(steps):
        z=z*z+c
        if not math.isfinite(z.real) or not math.isfinite(z.imag):
            raise Refusal('nonfinite iterate')
        mag=abs(z)
        if not math.isfinite(mag):
            raise Refusal('nonfinite magnitude')
        if i % 8 == 0 or mag>2 or i==steps-1:
            out.append((i+1,round(mag,12)))
        if mag>2: break
    return tuple(out)

def observation(k, domain, anchor, z0, c=complex(-.74543,.11301)):
    path=trajectory(z0,c)
    payload={'protocol':PROTOCOL,'domain':domain,'identity':anchor['identity'],
             'tip':anchor['tip'],'highwater':anchor['highwater'], 'epoch':anchor['epoch'],
             'source_digest':anchor['source_digest'],
             'julia':{'z0':[z0.real,z0.imag], 'c':[c.real,c.imag],
                      'steps':160,'trajectory_digest':sha(canonical(path))}}
    return {'payload':payload,'signature':k.sign(canonical(payload)).hex()}

def verify(pins, records, original, expected, *, min_domains=2):
    """Read-only adjudication, keyed by independently supplied trusted pin registry."""
    if not isinstance(original,bytes) or not isinstance(expected,dict) or set(expected)!={'identity','tip','highwater','epoch','source_digest'}:
        raise Refusal('source/anchor input')
    if (expected['source_digest'] != sha(original) or type(expected['highwater']) is not int
        or expected['highwater']<0 or type(expected['epoch']) is not int or expected['epoch']<0):
        raise Refusal('original source or anchor invalid')
    if (not isinstance(pins,dict) or not isinstance(records,list) or type(min_domains) is not int
        or not 2 <= min_domains <= 8 or len(pins)<min_domains or not 1 <= len(records)<=16):
        raise Refusal('witness inputs')
    if any(not isinstance(k,str) or not k or not isinstance(v,str) for k,v in pins.items()):
        raise Refusal('pin schema')
    seen=set();claims=[]
    for item in records:
        if not isinstance(item,dict) or set(item)!={'payload','signature'}:
            raise Refusal('record schema')
        p=item['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','identity','tip','highwater','epoch','source_digest','julia'}:
            raise Refusal('payload schema')
        domain=p['domain']
        if not isinstance(domain,str) or domain not in pins or domain in seen:
            raise Refusal('untrusted or duplicated domain')
        seen.add(domain)
        if (p['protocol']!=PROTOCOL or type(p['highwater']) is not int or p['highwater']<0
            or type(p['epoch']) is not int or p['epoch']<0 or p['source_digest']!=sha(original)):
            raise Refusal('invalid historical observation or source')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pins[domain])).verify(bytes.fromhex(item['signature']),canonical(p))
        except (ValueError,TypeError,AttributeError) as e:
            raise Refusal('bad key or signature') from e
        except Exception as e:
            raise Refusal('signature verification failure') from e
        j=p['julia']
        if not isinstance(j,dict) or set(j)!={'z0','c','steps','trajectory_digest'}:
            raise Refusal('Julia schema')
        try:
            z,c=j['z0'],j['c']
            if not isinstance(z,list) or len(z)!=2 or not isinstance(c,list) or len(c)!=2:
                raise Refusal('coordinate shape')
            if any(type(t) not in (int,float) for t in z+c):raise Refusal('coordinate type')
            path=trajectory(complex(*z),complex(*c),j['steps'])
        except (TypeError,ValueError,OverflowError) as e:
            raise Refusal('malformed Julia trajectory') from e
        if j['trajectory_digest'] != sha(canonical(path)):
            raise Refusal('trajectory mismatch')
        claims.append({'domain':domain,'signed_history':{k:p[k] for k in ('identity','tip','highwater','epoch','source_digest')},
                       'trajectory_digest':j['trajectory_digest'],'receipt_digest':sha(canonical(item))})
    if len(seen)<min_domains:
        return {'decision':'HOLD_MISSING_WITNESS','claims':claims,'external_finality':'HOLD'}
    histories={canonical(x['signed_history']) for x in claims}
    if len(histories)!=1:
        return {'decision':'HOLD_CONFLICT','claims':claims,'external_finality':'HOLD'}
    if claims[0]['signed_history']!=expected:
        return {'decision':'HOLD_ANCHOR','claims':claims,'external_finality':'HOLD'}
    return {'decision':'MATCH_AUTHENTICATED_HISTORY','claims':claims,
            'trajectories_differ':len({x['trajectory_digest'] for x in claims})>1,
            'independent_operator_control':'NOT ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.pins={f'origin-{i}':pub(k) for i,k in enumerate(self.keys)}
        self.original=b'original historical ledger bytes | SELF 061'
        self.anchor={'identity':'SELF','tip':'retained-59','highwater':59,'epoch':6,'source_digest':sha(self.original)}
        self.records=[observation(k,f'origin-{i}',self.anchor, complex(.1+i*.21,.2)) for i,k in enumerate(self.keys)]
    def check(self,**kwargs):
        return verify(kwargs.get('pins',self.pins),kwargs.get('records',self.records),
                      kwargs.get('original',self.original),kwargs.get('anchor',self.anchor))
    def test_distinct_trajectories_matching_history(self):
        r=self.check();self.assertEqual(r['decision'],'MATCH_AUTHENTICATED_HISTORY');self.assertTrue(r['trajectories_differ'])
    def test_same_trajectory_matching_history(self):
        rr=[self.records[0],observation(self.keys[1],'origin-1',self.anchor,complex(.1,.2))]
        self.assertFalse(self.check(records=rr)['trajectories_differ'])
    def test_julia_repeat_determinism(self):
        self.assertEqual(trajectory(complex(.1,.2),complex(-.74543,.11301)),trajectory(complex(.1,.2),complex(-.74543,.11301)))
    def test_bounded_iterations(self):
        with self.assertRaises(Refusal):trajectory(0j,0j,513)
    def test_nonfinite_julia_input(self):
        with self.assertRaises(Refusal):trajectory(complex(float('nan'),0),0j)
    def test_nonfinite_iterate(self):
        with self.assertRaises(Refusal):trajectory(complex(1e308,0),1+1j)
    def test_altered_original_bytes(self):
        with self.assertRaises(Refusal):self.check(original=b'altered')
    def test_mismatched_source_digest(self):
        a=copy.deepcopy(self.anchor);a['source_digest']='0'*64
        with self.assertRaises(Refusal):self.check(anchor=a)
    def test_substituted_key(self):
        pins=self.pins.copy();pins['origin-1']=pub(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):self.check(pins=pins)
    def test_forged_signature(self):
        r=copy.deepcopy(self.records);r[0]['signature']='00'
        with self.assertRaises(Refusal):self.check(records=r)
    def test_unsigned_trajectory_change(self):
        r=copy.deepcopy(self.records);r[0]['payload']['julia']['z0']=[0,0]
        with self.assertRaises(Refusal):self.check(records=r)
    def test_signed_forged_trajectory_digest(self):
        r=copy.deepcopy(self.records);r[0]['payload']['julia']['trajectory_digest']='0'*64
        r[0]['signature']=self.keys[0].sign(canonical(r[0]['payload'])).hex()
        with self.assertRaises(Refusal):self.check(records=r)
    def test_conflicting_tip_retains_both(self):
        a=self.anchor.copy();a['tip']='competing-tip';r=[self.records[0],observation(self.keys[1],'origin-1',a,.31+.2j)]
        result=self.check(records=r);self.assertEqual(result['decision'],'HOLD_CONFLICT');self.assertEqual(len(result['claims']),2)
    def test_conflicting_highwater(self):
        a=self.anchor.copy();a['highwater']=60;r=[self.records[0],observation(self.keys[1],'origin-1',a,.31+.2j)]
        self.assertEqual(self.check(records=r)['decision'],'HOLD_CONFLICT')
    def test_stale_external_anchor(self):
        a=self.anchor.copy();a['tip']='older'
        self.assertEqual(self.check(anchor=a)['decision'],'HOLD_ANCHOR')
    def test_duplicate_witness_not_counted(self):
        with self.assertRaises(Refusal):self.check(records=[self.records[0],self.records[0]])
    def test_missing_witness_holds(self):
        self.assertEqual(self.check(records=self.records[:1])['decision'],'HOLD_MISSING_WITNESS')
    def test_unknown_domain(self):
        r=[self.records[0],observation(self.keys[1],'unregistered',self.anchor,.2+.1j)]
        with self.assertRaises(Refusal):self.check(records=r)
    def test_boolean_epoch_rejected(self):
        r=copy.deepcopy(self.records);r[1]['payload']['epoch']=True
        r[1]['signature']=self.keys[1].sign(canonical(r[1]['payload'])).hex()
        with self.assertRaises(Refusal):self.check(records=r)
    def test_no_mutation_of_inputs(self):
        p=copy.deepcopy(self.pins); r=copy.deepcopy(self.records); a=copy.deepcopy(self.anchor)
        self.check();self.assertEqual((self.pins,self.records,self.anchor),(p,r,a))

if __name__=='__main__':unittest.main()