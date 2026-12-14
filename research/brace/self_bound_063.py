"""SELF-BOUND-063: Jacobi frame reconciliation without implied witness authority.

Offline cryptographic fixture. Public keys are provisioned by the caller, not independently attested.
Run: python -W error::ResourceWarning -m unittest self_bound_063.py -v
"""
import copy
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')

def digest(b):
    return hashlib.sha256(b).hexdigest()

def public(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def sign(k, payload):
    return {'payload':payload,'signature':k.sign(canonical(payload)).hex()}

def verify(pk, doc):
    try:
        if set(doc) != {'payload','signature'}: raise Refusal('signed record fields')
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(doc['signature']),canonical(doc['payload']))
    except Exception as e:
        raise Refusal('signature invalid') from e

def finite(v):
    return type(v) in (int,float) and math.isfinite(v)

def vector(v):
    if not isinstance(v,list) or len(v)!=2 or not all(finite(z) for z in v):
        raise Refusal('invalid vector')
    return v

def matrix(m):
    if not isinstance(m,list) or len(m)!=2 or not all(isinstance(r,list) and len(r)==2 for r in m):
        raise Refusal('invalid matrix')
    if not all(finite(z) for r in m for z in r): raise Refusal('nonfinite matrix')
    a,b=m[0];c,d=m[1]
    if abs(a*a+c*c-1)>1e-10 or abs(b*b+d*d-1)>1e-10 or abs(a*b+c*d)>1e-10 or abs(a*d-b*c-1)>1e-10:
        raise Refusal('not a proper orthogonal rotation')
    return m

def multiply(m,v):
    return [m[0][0]*v[0]+m[0][1]*v[1],m[1][0]*v[0]+m[1][1]*v[1]]

def inverse_rotate(m,v):
    return [m[0][0]*v[0]+m[1][0]*v[1],m[0][1]*v[0]+m[1][1]*v[1]]

def jacobi_eigenframe(a):
    """Construct a proper rotation diagonalizing a symmetric 2x2 matrix."""
    if not isinstance(a,list) or len(a)!=2 or any(not isinstance(r,list) or len(r)!=2 for r in a):
        raise Refusal('invalid symmetric matrix')
    (x,y),(z,w)=a
    if not all(finite(t) for t in (x,y,z,w)) or abs(y-z)>1e-12:
        raise Refusal('not finite symmetric')
    theta=.5*math.atan2(2*y,x-w)
    cs,sn=math.cos(theta),math.sin(theta)
    r=[[cs,-sn],[sn,cs]]
    # Return orthogonal eigenbasis and diagonalized entries.
    ar0=[x*cs+y*sn,z*cs+w*sn]
    ar1=[-x*sn+y*cs,-z*sn+w*cs]
    off=-sn*ar0[0]+cs*ar0[1]
    if abs(off)>1e-9:raise Refusal('diagonalization failed')
    return r,[cs*ar0[0]+sn*ar0[1],-sn*ar1[0]+cs*ar1[1]]

def observe(key, domain, rotation, canonical_state, anchor, original):
    state=multiply(rotation,canonical_state)
    p={'protocol':'SELF-BOUND-063/observation-v1','domain':domain,'rotation':rotation,
       'coordinates':state,'history':anchor,'source_digest':digest(original)}
    return sign(key,p)

def reconcile(records,pins,anchor,original,min_witnesses=2,tol=1e-9):
    """Read-only comparison; never admits authority or changes stored history."""
    if type(original) is not bytes or len(original)>65536:raise Refusal('original bytes bound')
    if not isinstance(records,list) or not isinstance(pins,dict) or len(records)<min_witnesses or min_witnesses<2:
        return {'decision':'HOLD_MISSING_WITNESS','claims':[],'external_finality':'HOLD'}
    if not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch'} or type(anchor['highwater']) is not int or type(anchor['epoch']) is not int:
        raise Refusal('invalid anchor')
    observed=[]; domains=set(); keys=set()
    for rec in records:
        if not isinstance(rec,dict) or set(rec)!={'payload','signature'} or not isinstance(rec['payload'],dict): raise Refusal('record shape')
        p=rec['payload']
        if set(p)!={'protocol','domain','rotation','coordinates','history','source_digest'} or p['protocol']!='SELF-BOUND-063/observation-v1':
            raise Refusal('protocol fields')
        domain=p['domain']
        if not isinstance(domain,str) or domain not in pins or domain in domains:raise Refusal('duplicate/unknown domain')
        pk=pins[domain]
        if not isinstance(pk,str) or pk in keys:raise Refusal('duplicate key')
        verify(pk,rec)
        domains.add(domain);keys.add(pk)
        if p['source_digest']!=digest(original):raise Refusal('original source mismatch')
        if not isinstance(p['history'],dict) or set(p['history'])!=set(anchor) or type(p['history']['highwater']) is not int or type(p['history']['epoch']) is not int:
            raise Refusal('invalid claim')
        m=matrix(p['rotation']);v=vector(p['coordinates'])
        base=inverse_rotate(m,v)
        observed.append({'domain':domain,'history':p['history'],'canonical':base,'receipt_digest':digest(canonical(rec))})
    histories={canonical(x['history']) for x in observed}
    if len(histories)>1:return {'decision':'HOLD_CONFLICT','claims':observed,'external_finality':'HOLD'}
    if observed[0]['history']!=anchor:return {'decision':'HOLD_ANCHOR','claims':observed,'external_finality':'HOLD'}
    base=observed[0]['canonical']
    if any(max(abs(a-b) for a,b in zip(base,x['canonical']))>tol for x in observed[1:]):
        return {'decision':'HOLD_FRAME_DISAGREEMENT','claims':observed,'external_finality':'HOLD'}
    return {'decision':'MATCH_SIGNED_HISTORY_AND_FRAME','claims':observed,'independent_control':'NOT_ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.pins={f'origin-{i}':public(k) for i,k in enumerate(self.keys)}
        self.anchor={'identity':'SELF','tip':'tip-19','highwater':19,'epoch':4}
        self.original=b'original genesis source bytes'
        self.r1=[[1.0,0.0],[0.0,1.0]]
        self.r2=[[0.0,-1.0],[1.0,0.0]]
        self.records=[observe(self.keys[0],'origin-0',self.r1,[3,4],self.anchor,self.original),observe(self.keys[1],'origin-1',self.r2,[3,4],self.anchor,self.original)]
    def test_matching_rotated_frames(self):self.assertEqual(reconcile(self.records,self.pins,self.anchor,self.original)['decision'],'MATCH_SIGNED_HISTORY_AND_FRAME')
    def test_jacobi_diagonalization(self):
        r,d=jacobi_eigenframe([[5.0,2.0],[2.0,1.0]]);self.assertAlmostEqual(sum(d),6)
        self.assertAlmostEqual(d[0]*d[1],1.0)
        matrix(r)
    def test_norm_conservation(self):
        q=multiply(self.r2,[3,4]);self.assertAlmostEqual(math.hypot(*q),5)
    def test_recovered_canonical_coordinates(self):self.assertEqual(inverse_rotate(self.r2,multiply(self.r2,[3,4])),[3.0,4.0])
    def test_source_tamper(self):
        with self.assertRaises(Refusal):reconcile(self.records,self.pins,self.anchor,b'other')
    def test_forged_signature(self):
        rec=copy.deepcopy(self.records);rec[1]['signature']=rec[0]['signature']
        with self.assertRaises(Refusal):reconcile(rec,self.pins,self.anchor,self.original)
    def test_substitute_signer(self):
        pins=dict(self.pins);pins['origin-1']=public(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):reconcile(self.records,pins,self.anchor,self.original)
    def test_same_key_twice(self):
        pins=dict(self.pins);pins['origin-1']=pins['origin-0']
        with self.assertRaises(Refusal):reconcile(self.records,pins,self.anchor,self.original)
    def test_duplicate_domain(self):
        rec=copy.deepcopy(self.records);rec[1]=rec[0]
        with self.assertRaises(Refusal):reconcile(rec,self.pins,self.anchor,self.original)
    def test_missing_witness(self):self.assertEqual(reconcile(self.records[:1],self.pins,self.anchor,self.original)['decision'],'HOLD_MISSING_WITNESS')
    def test_conflicting_history(self):
        rec=copy.deepcopy(self.records);a=dict(self.anchor);a['tip']='competing'
        rec[1]=observe(self.keys[1],'origin-1',self.r2,[3,4],a,self.original)
        out=reconcile(rec,self.pins,self.anchor,self.original);self.assertEqual(out['decision'],'HOLD_CONFLICT');self.assertEqual(len(out['claims']),2)
    def test_conflicting_highwater(self):
        rec=copy.deepcopy(self.records);a=dict(self.anchor);a['highwater']=20
        rec[1]=observe(self.keys[1],'origin-1',self.r2,[3,4],a,self.original)
        self.assertEqual(reconcile(rec,self.pins,self.anchor,self.original)['decision'],'HOLD_CONFLICT')
    def test_stale_anchor(self):
        a=dict(self.anchor);a['tip']='stale'
        self.assertEqual(reconcile(self.records,self.pins,a,self.original)['decision'],'HOLD_ANCHOR')
    def test_frame_disagreement(self):
        rec=copy.deepcopy(self.records);rec[1]=observe(self.keys[1],'origin-1',self.r2,[3,5],self.anchor,self.original)
        self.assertEqual(reconcile(rec,self.pins,self.anchor,self.original)['decision'],'HOLD_FRAME_DISAGREEMENT')
    def test_reflection_rejected(self):
        rec=copy.deepcopy(self.records);rec[1]=observe(self.keys[1],'origin-1',[[1,0],[0,-1]],[3,4],self.anchor,self.original)
        with self.assertRaises(Refusal):reconcile(rec,self.pins,self.anchor,self.original)
    def test_nonorthogonal_rejected(self):
        rec=copy.deepcopy(self.records);rec[1]=observe(self.keys[1],'origin-1',[[2,0],[0,1]],[3,4],self.anchor,self.original)
        with self.assertRaises(Refusal):reconcile(rec,self.pins,self.anchor,self.original)
    def test_nonfinite_rejected(self):
        rec=copy.deepcopy(self.records);rec[1]['payload']['coordinates']=[float('nan'),4]
        with self.assertRaises(Refusal):reconcile(rec,self.pins,self.anchor,self.original)
    def test_malformed_anchor(self):
        with self.assertRaises(Refusal):reconcile(self.records,self.pins,{'tip':'t'},self.original)
    def test_retains_inputs(self):
        copyrec=copy.deepcopy(self.records);reconcile(self.records,self.pins,self.anchor,self.original)
        self.assertEqual(self.records,copyrec)
    def test_json_roundtrip(self):
        rec=json.loads(canonical(self.records));self.assertEqual(reconcile(rec,self.pins,self.anchor,self.original)['decision'],'MATCH_SIGNED_HISTORY_AND_FRAME')

if __name__=='__main__':unittest.main()