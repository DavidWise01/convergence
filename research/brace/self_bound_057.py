"""SELF-BOUND-057: Hilbert witness coordinates are descriptive, never authority.

Finite-dimensional Hilbert-space projection of signed observations. Exact
historical equality and Ed25519 trust pins remain mandatory for MATCH.
No physical measurement, infinite-dimensional proof, or external custody.
Run: python -W error::ResourceWarning -m unittest self_bound_057.py -v
"""
from __future__ import annotations
import copy, hashlib, json, math, unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def sha(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def pub(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def signed(key, identity, tip, highwater, epoch, original_digest, coords):
    p={'protocol':'SELF-BOUND-057/hilbert-v1','identity':identity,'tip':tip,
       'highwater':highwater,'epoch':epoch,'original_digest':original_digest,
       'coordinates':list(coords)}
    return {'payload':p,'signature':key.sign(canonical(p)).hex()}

def finite_vector(v, dimension):
    if not isinstance(v,list) or len(v)!=dimension or not (2<=dimension<=16):
        raise Refusal('coordinate dimension')
    if any(type(x) not in (float,int) or not math.isfinite(x) or abs(x)>1e6 for x in v):
        raise Refusal('coordinate bounds')
    return [float(x) for x in v]

def projection(v, axis):
    v=finite_vector(v,len(axis));axis=finite_vector(axis,len(v))
    den=math.fsum(t*t for t in axis)
    if den==0:raise Refusal('zero basis vector')
    alpha=math.fsum(v[i]*axis[i] for i in range(len(v)))/den
    parallel=[alpha*t for t in axis]
    orthogonal=[v[i]-parallel[i] for i in range(len(v))]
    return {'parallel':parallel,'orthogonal':orthogonal,
            'squared_residual':math.fsum(x*x for x in orthogonal)}

def verify(pins, records, anchor, original_bytes, axis, min_domains=2):
    """Read-only verifier: geometric proximity can never authorize a state."""
    if type(original_bytes) is not bytes or len(original_bytes)>65536:
        raise Refusal('source bounds')
    if not isinstance(pins,list) or not isinstance(records,list) or len(pins)!=len(records) or len(pins)<min_domains or min_domains<2:
        raise Refusal('witness count')
    if not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch','original_digest'}:
        raise Refusal('anchor schema')
    if type(anchor['highwater']) is not int or anchor['highwater']<0 or type(anchor['epoch']) is not int or anchor['epoch']<0:
        raise Refusal('anchor bounds')
    original_digest=hashlib.sha256(original_bytes).hexdigest()
    if anchor['original_digest']!=original_digest:raise Refusal('original digest pin')
    dimension=len(axis) if isinstance(axis,list) else 0
    axis=finite_vector(axis,dimension)
    if math.fsum(x*x for x in axis)==0:raise Refusal('zero axis')
    seen=set();observations=[]
    for pin,record in zip(pins,records):
        if not isinstance(pin,dict) or set(pin)!={'domain','public_key'} or not isinstance(record,dict) or set(record)!={'payload','signature'}:
            raise Refusal('witness schema')
        domain,pk=pin['domain'],pin['public_key']
        if not isinstance(domain,str) or not domain or domain in seen or not isinstance(pk,str):raise Refusal('domain pin')
        seen.add(domain)
        p=record['payload']
        required={'protocol','identity','tip','highwater','epoch','original_digest','coordinates'}
        if not isinstance(p,dict) or set(p)!=required or p['protocol']!='SELF-BOUND-057/hilbert-v1':raise Refusal('claim schema')
        if type(p['highwater']) is not int or p['highwater']<0 or type(p['epoch']) is not int or p['epoch']<0:
            raise Refusal('claim bounds')
        if not isinstance(p['identity'],str) or not p['identity'] or not isinstance(p['tip'],str) or not p['tip']:
            raise Refusal('claim identity')
        v=finite_vector(p['coordinates'],dimension)
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(record['signature']),canonical(p))
        except Exception as exc:raise Refusal('invalid signature') from exc
        if p['original_digest']!=original_digest:raise Refusal('claim source digest')
        observations.append({'domain':domain,'claim':p,'receipt_digest':sha(record),'projection':projection(v,axis)})
    # Provenance fields are discrete. Geometric coordinates are *never* the basis for approval.
    historical=[{k:o['claim'][k] for k in ('identity','tip','highwater','epoch','original_digest')} for o in observations]
    if any(x!=historical[0] for x in historical[1:]):
        return {'decision':'HOLD_CONFLICT','observations':observations,'external_finality':'HOLD'}
    if historical[0]!=anchor:
        return {'decision':'HOLD_ANCHOR','observations':observations,'external_finality':'HOLD'}
    return {'decision':'MATCHED_AUTHENTICATED_HISTORY','observations':observations,
            'operator_independence':'NOT_ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.source=b'original bytes of synthetic SELF witness record'
        digest=hashlib.sha256(self.source).hexdigest()
        self.anchor={'identity':'SELF','tip':'tip-7','highwater':7,'epoch':3,'original_digest':digest}
        self.pins=[{'domain':f'fixture-{i}','public_key':pub(k)} for i,k in enumerate(self.keys)]
        self.records=[signed(k,'SELF','tip-7',7,3,digest,c) for k,c in zip(self.keys,[[0.1,0.2,0.3],[0.100001,0.2,0.3]])]
        self.axis=[1.0,0.0,0.0]
    def run_verifier(self,**kw):
        return verify(kw.get('pins',self.pins),kw.get('records',self.records),kw.get('anchor',self.anchor),kw.get('source',self.source),kw.get('axis',self.axis))
    def test_match_exact_history_different_geometry(self):
        self.assertEqual(self.run_verifier()['decision'],'MATCHED_AUTHENTICATED_HISTORY')
    def test_geometric_projection(self):
        x=projection([2,3,4],[1,0,0]);self.assertEqual(x['parallel'],[2,0,0]);self.assertEqual(x['squared_residual'],25)
    def test_zero_axis_rejected(self):
        with self.assertRaises(Refusal):self.run_verifier(axis=[0,0,0])
    def test_short_axis_rejected(self):
        with self.assertRaises(Refusal):self.run_verifier(axis=[1])
    def test_nan_rejected(self):
        with self.assertRaises(Refusal):projection([0.0,math.nan,0.0],self.axis)
    def test_inf_rejected(self):
        with self.assertRaises(Refusal):projection([0.0,math.inf,0.0],self.axis)
    def test_substituted_signer(self):
        pins=copy.deepcopy(self.pins);pins[0]['public_key']=self.pins[1]['public_key']
        with self.assertRaises(Refusal):self.run_verifier(pins=pins)
    def test_forged_claim_coordinate(self):
        rs=copy.deepcopy(self.records);rs[0]['payload']['coordinates'][0]=0.0
        with self.assertRaises(Refusal):self.run_verifier(records=rs)
    def test_duplicate_domain(self):
        pins=copy.deepcopy(self.pins);pins[1]['domain']=pins[0]['domain']
        with self.assertRaises(Refusal):self.run_verifier(pins=pins)
    def test_missing_second_witness(self):
        with self.assertRaises(Refusal):self.run_verifier(pins=self.pins[:1],records=self.records[:1])
    def test_altered_original_bytes(self):
        with self.assertRaises(Refusal):self.run_verifier(source=b'forged')
    def test_claim_source_digest_mismatch(self):
        r=copy.deepcopy(self.records);p=r[1]['payload'];p['original_digest']='0'*64;r[1]['signature']=self.keys[1].sign(canonical(p)).hex()
        with self.assertRaises(Refusal):self.run_verifier(records=r)
    def test_conflicting_tip_despite_near_identical_geometry(self):
        r=copy.deepcopy(self.records);p=r[1]['payload'];p['tip']='fork';p['coordinates']=[0.1,0.2,0.3];r[1]['signature']=self.keys[1].sign(canonical(p)).hex()
        self.assertEqual(self.run_verifier(records=r)['decision'],'HOLD_CONFLICT')
    def test_conflicting_highwater(self):
        r=copy.deepcopy(self.records);p=r[1]['payload'];p['highwater']=8;r[1]['signature']=self.keys[1].sign(canonical(p)).hex()
        self.assertEqual(self.run_verifier(records=r)['decision'],'HOLD_CONFLICT')
    def test_stale_anchor(self):
        a=copy.deepcopy(self.anchor);a['highwater']=6
        self.assertEqual(self.run_verifier(anchor=a)['decision'],'HOLD_ANCHOR')
    def test_original_inputs_unmodified(self):
        before=copy.deepcopy(self.records);self.run_verifier();self.assertEqual(before,self.records)
    def test_signed_far_apart_vectors_still_match_history(self):
        r=copy.deepcopy(self.records);p=r[1]['payload'];p['coordinates']=[999,99,-99];r[1]['signature']=self.keys[1].sign(canonical(p)).hex()
        self.assertEqual(self.run_verifier(records=r)['decision'],'MATCHED_AUTHENTICATED_HISTORY')
    def test_bool_coordinate_rejected(self):
        with self.assertRaises(Refusal):projection([True,0,0],[1,0,0])

if __name__=='__main__':unittest.main()
