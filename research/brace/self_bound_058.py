"""SELF-BOUND-058: Jacobi frame conservation and signed-history refusal.

Local synthetic signing fixtures; no independent external custody.
Run: python -W error::ResourceWarning -m unittest self_bound_058.py -v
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

def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def digest(b):
    return hashlib.sha256(b).hexdigest()

def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def rotation(theta):
    return [[math.cos(theta), -math.sin(theta)], [math.sin(theta), math.cos(theta)]]

def jacobi_rotation(a, b, d):
    """Givens/Jacobi rotation diagonalizing [[a,b],[b,d]] up to roundoff."""
    if not all(math.isfinite(float(x)) for x in (a,b,d)):
        raise Refusal('nonfinite symmetric matrix')
    theta=0.5*math.atan2(2*b, a-d)
    return rotation(theta)

def transpose(m):
    return [[m[0][0],m[1][0]],[m[0][1],m[1][1]]]

def matvec(m,v):
    return [m[i][0]*v[0]+m[i][1]*v[1] for i in (0,1)]

def valid_rotation(r):
    if not isinstance(r,list) or len(r)!=2 or any(not isinstance(row,list) or len(row)!=2 for row in r):
        raise Refusal('matrix shape')
    if any(type(x) not in (int,float) or not math.isfinite(x) for row in r for x in row):
        raise Refusal('invalid matrix')
    col0=[r[0][0],r[1][0]]; col1=[r[0][1],r[1][1]]
    dot=lambda x,y:sum(a*b for a,b in zip(x,y))
    determinant=r[0][0]*r[1][1]-r[0][1]*r[1][0]
    if any(abs(v)>1e-10 for v in (dot(col0,col0)-1,dot(col1,col1)-1,dot(col0,col1),determinant-1)):
        raise Refusal('non-orthogonal or reflected frame')

def signed_observation(key, domain, anchor, source, frame, world):
    valid_rotation(frame)
    values=matvec(frame,world)
    payload={'protocol':'SELF-BOUND-058/1','domain':domain,'identity':anchor['identity'],
             'tip':anchor['tip'],'highwater':anchor['highwater'],'epoch':anchor['epoch'],
             'source_digest':digest(source),'frame':frame,'coordinates':values}
    return {'payload':payload,'signature':key.sign(canon(payload)).hex()}

def verify(observations, keys, original, anchor, expected_world, tolerance=1e-8):
    if not isinstance(observations,list) or len(observations)<2:
        raise Refusal('minimum two signed observations')
    if not isinstance(keys,dict) or len(keys)<2 or len(set(keys.values()))!=len(keys):
        raise Refusal('separately pinned keys required')
    if not isinstance(original,bytes):
        raise Refusal('original bytes missing')
    if not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch'} or type(anchor['highwater']) is not int or type(anchor['epoch']) is not int or anchor['highwater']<0 or anchor['epoch']<0:
        raise Refusal('invalid anchor')
    if (not isinstance(expected_world,list) or len(expected_world)!=2 or
        any(type(x) not in (float,int) or not math.isfinite(x) for x in expected_world)):
        raise Refusal('invalid canonical coordinates')
    if not isinstance(tolerance,(int,float)) or not 0<tolerance<=1e-6:
        raise Refusal('invalid tolerance')
    seen=set(); claims=[]
    for rec in observations:
        if not isinstance(rec,dict) or set(rec)!={'payload','signature'} or not isinstance(rec['payload'],dict):
            raise Refusal('record schema')
        p=rec['payload']; fields={'protocol','domain','identity','tip','highwater','epoch','source_digest','frame','coordinates'}
        if set(p)!=fields or p['protocol']!='SELF-BOUND-058/1':
            raise Refusal('payload schema')
        dom=p['domain']
        if not isinstance(dom,str) or dom not in keys or dom in seen:
            raise Refusal('unknown or duplicate domain')
        seen.add(dom)
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(keys[dom])).verify(bytes.fromhex(rec['signature']),canon(p))
        except Exception as exc:
            raise Refusal('invalid signature') from exc
        if p['source_digest']!=digest(original):
            raise Refusal('original-byte mismatch')
        valid_rotation(p['frame'])
        v=p['coordinates']
        if not isinstance(v,list) or len(v)!=2 or any(type(x) not in (float,int) or not math.isfinite(x) for x in v):
            raise Refusal('invalid coordinates')
        recovered=matvec(transpose(p['frame']),v)
        if any(abs(a-b)>tolerance for a,b in zip(recovered,expected_world)):
            raise Refusal('coordinate provenance mismatch')
        claims.append({'domain':dom,'history':{k:p[k] for k in ('identity','tip','highwater','epoch')},'receipt_digest':digest(canon(rec)),'world':recovered})
    histories={canon(c['history']) for c in claims}
    if len(histories)>1:
        return {'decision':'HOLD_CONFLICT','claims':claims,'external_finality':'HOLD'}
    history=claims[0]['history']
    if history!=anchor:
        return {'decision':'HOLD_ANCHOR','claims':claims,'external_finality':'HOLD'}
    return {'decision':'MATCH_SIGNED_HISTORY','claims':claims,'independence':'NOT_ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.k=[Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()]
        self.keys={'A':pub(self.k[0]),'B':pub(self.k[1])}
        self.source=b'synthetic original genesis\x00sealed'
        self.anchor={'identity':'SELF','tip':'tip-13','highwater':13,'epoch':4}
        self.world=[3.0,4.0]
        self.rots=[rotation(0),rotation(1.13)]
        self.recs=[signed_observation(k,dom,self.anchor,self.source,r,self.world) for k,dom,r in zip(self.k,self.keys,self.rots)]
    def run_verify(self,**kw):
        return verify(kw.get('records',self.recs),kw.get('keys',self.keys),kw.get('source',self.source),kw.get('anchor',self.anchor),kw.get('world',self.world))
    def resign(self,i,change):
        rec=copy.deepcopy(self.recs[i]);rec['payload'].update(change)
        rec['signature']=self.k[i].sign(canon(rec['payload'])).hex()
        return rec
    def test_matching_rotated_frames(self):self.assertEqual(self.run_verify()['decision'],'MATCH_SIGNED_HISTORY')
    def test_jacobi_rotation_diagonalizes(self):
        a,b,d=5.,2.,1.;r=jacobi_rotation(a,b,d)
        u=matvec(r,[1.,0.]);v=matvec(r,[0.,1.]);
        bilinear=lambda x,y:a*x[0]*y[0]+b*(x[0]*y[1]+x[1]*y[0])+d*x[1]*y[1]
        self.assertAlmostEqual(bilinear(u,v),0.,places=10)
    def test_conserved_norm(self):
        for r in self.rots:
            y=matvec(r,self.world);self.assertAlmostEqual(sum(x*x for x in y),25)
    def test_different_frames_same_history(self):self.assertEqual(self.run_verify()['decision'],'MATCH_SIGNED_HISTORY')
    def test_conflicting_tip_holds(self):
        r=self.resign(1,{'tip':'fork'});ans=self.run_verify(records=[self.recs[0],r]);self.assertEqual((ans['decision'],len(ans['claims'])),('HOLD_CONFLICT',2))
    def test_conflicting_highwater_holds(self):
        r=self.resign(1,{'highwater':12});self.assertEqual(self.run_verify(records=[self.recs[0],r])['decision'],'HOLD_CONFLICT')
    def test_stale_anchor_holds(self):
        a=dict(self.anchor,highwater=12);self.assertEqual(self.run_verify(anchor=a)['decision'],'HOLD_ANCHOR')
    def test_modified_source_rejects(self):
        with self.assertRaises(Refusal):self.run_verify(source=b'altered')
    def test_substituted_key_rejects(self):
        with self.assertRaises(Refusal):self.run_verify(keys={'A':self.keys['B'],'B':self.keys['A']})
    def test_forged_signature_rejects(self):
        r=copy.deepcopy(self.recs);r[1]['signature']='00'
        with self.assertRaises(Refusal):self.run_verify(records=r)
    def test_duplicate_domain_rejects(self):
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0],self.recs[0]])
    def test_duplicate_public_key_rejects(self):
        with self.assertRaises(Refusal):self.run_verify(keys={'A':self.keys['A'],'B':self.keys['A']})
    def test_reflection_rejects(self):
        r=self.resign(1,{'frame':[[1.,0.],[0.,-1.]]})
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0],r])
    def test_shear_rejects(self):
        r=self.resign(1,{'frame':[[1.,1.],[0.,1.]]})
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0],r])
    def test_forged_coordinate_rejects(self):
        r=self.resign(1,{'coordinates':[1.,2.]})
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0],r])
    def test_nonfinite_coordinate_rejects(self):
        r=copy.deepcopy(self.recs[1]);r['payload']['coordinates']=[float('nan'),0.]
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0],r])
    def test_missing_witness_rejects(self):
        with self.assertRaises(Refusal):self.run_verify(records=[self.recs[0]])
    def test_mutation_does_not_change_original(self):
        before=copy.deepcopy(self.recs);self.run_verify();self.assertEqual(before,self.recs)

if __name__=='__main__':unittest.main()