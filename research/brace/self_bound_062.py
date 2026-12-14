"""SELF-BOUND-062: Hilbert coherence is not historical authority.

Synthetic offline fixtures. Not evidence of independently controlled custodians.
Run: python -W error::ResourceWarning -m unittest self_bound_062.py -v
"""
import copy
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

PROTOCOL = 'SELF-BOUND-062/HILBERT-1'
class Refusal(ValueError):
    pass

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def sha(v):
    return hashlib.sha256(v).hexdigest()

def public(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def amplitude_vector(values):
    if not isinstance(values, (list,tuple)) or not (1 <= len(values) <= 16):
        raise Refusal('invalid vector dimensions')
    if any(not isinstance(v, (list,tuple)) or len(v)!=2 or any(type(t) not in (float,int) or not math.isfinite(t) for t in v) for v in values):
        raise Refusal('invalid complex coordinates')
    vector = [complex(a,b) for a,b in values]
    norm = math.sqrt(sum(abs(v)**2 for v in vector))
    if norm <= 1e-12:
        raise Refusal('zero vector')
    return [v/norm for v in vector]

def overlap(a,b):
    x,y=amplitude_vector(a),amplitude_vector(b)
    if len(x)!=len(y):
        raise Refusal('dimension mismatch')
    inner=sum(u.conjugate()*v for u,v in zip(x,y))
    return min(1.0, abs(inner)**2)

def statement(key,domain,history,source_digest,coordinates):
    payload={'protocol':PROTOCOL,'domain':domain,'history':copy.deepcopy(history),
             'source_digest':source_digest,'coordinates':coordinates}
    return {'payload':payload,'signature':key.sign(canonical(payload)).hex()}

def verify(records,pins,original,anchor,minimum=2):
    if not isinstance(original,bytes):
        raise Refusal('original must be bytes')
    if not isinstance(records,list) or not isinstance(pins,dict) or type(minimum) is not int or minimum<2:
        raise Refusal('invalid witness input')
    if not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch'}:
        raise Refusal('anchor schema')
    if type(anchor['highwater']) is not int or type(anchor['epoch']) is not int or anchor['highwater']<0 or anchor['epoch']<0:
        raise Refusal('anchor values')
    expected_digest=sha(original)
    claims=[]; seen=set(); vectors=[]
    for item in records:
        if not isinstance(item,dict) or set(item)!={'payload','signature'}:
            raise Refusal('record schema')
        p=item['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','history','source_digest','coordinates'} or p['protocol']!=PROTOCOL:
            raise Refusal('payload schema')
        domain=p['domain']
        if not isinstance(domain,str) or domain not in pins or domain in seen or not isinstance(pins[domain],str):
            raise Refusal('unknown or duplicate signer')
        seen.add(domain)
        if not isinstance(p['history'],dict) or set(p['history'])!={'identity','tip','highwater','epoch'}:
            raise Refusal('history schema')
        h=p['history']
        if (not isinstance(h['identity'],str) or not h['identity'] or not isinstance(h['tip'],str) or not h['tip']
            or type(h['highwater']) is not int or type(h['epoch']) is not int or h['highwater']<0 or h['epoch']<0):
            raise Refusal('invalid history')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pins[domain])).verify(bytes.fromhex(item['signature']),canonical(p))
        except Exception as err:
            raise Refusal('signature invalid') from err
        if p['source_digest']!=expected_digest:
            raise Refusal('source digest mismatch')
        vec=amplitude_vector(p['coordinates'])
        vectors.append(vec)
        claims.append({'domain':domain,'history':copy.deepcopy(h),'signed_digest':sha(canonical(item))})
    if len(claims)<minimum:
        return {'decision':'HOLD_MISSING','claims':claims,'external_finality':'HOLD'}
    observations={canonical(x['history']) for x in claims}
    # Calculate overlap only as analysis of coordinates, never as authority.
    overlaps=[]
    for i in range(len(vectors)):
        for j in range(i+1,len(vectors)):
            if len(vectors[i])!=len(vectors[j]):
                raise Refusal('dimension mismatch')
            overlaps.append(round(min(1.0,abs(sum(a.conjugate()*b for a,b in zip(vectors[i],vectors[j])))**2),12))
    if len(observations)>1:
        decision='HOLD_CONFLICT'
    elif claims[0]['history']!=anchor:
        decision='HOLD_ANCHOR'
    else:
        decision='MATCH_SIGNED_HISTORY'
    return {'decision':decision,'claims':claims,'overlaps':overlaps,
            'independent_operator_control':'NOT_ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.pins={f'domain-{i}':public(k) for i,k in enumerate(self.keys)}
        self.original=b'original synthetic historical payload'
        self.history={'identity':'SELF','tip':'tip-4','highwater':4,'epoch':2}
        self.vectors=[[[1.,0.],[0.,0.]],[[0.,1.],[0.,0.]]]
        self.records=[statement(k,f'domain-{i}',self.history,sha(self.original),v) for i,(k,v) in enumerate(zip(self.keys,self.vectors))]
    def runverify(self,**kw):
        return verify(kw.get('records',self.records),kw.get('pins',self.pins),kw.get('original',self.original),kw.get('anchor',self.history))
    def test_global_phase_has_unit_overlap(self):self.assertAlmostEqual(overlap(self.vectors[0],self.vectors[1]),1)
    def test_orthogonal_zero_overlap(self):self.assertAlmostEqual(overlap([[1,0],[0,0]],[[0,0],[1,0]]),0)
    def test_normalization(self):self.assertAlmostEqual(overlap([[4,0],[0,0]],[[9,0],[0,0]]),1)
    def test_dimension_mismatch(self):
        with self.assertRaises(Refusal):overlap([[1,0]],[[1,0],[0,0]])
    def test_zero_vector(self):
        with self.assertRaises(Refusal):overlap([[0,0]],[[1,0]])
    def test_nan(self):
        with self.assertRaises(Refusal):overlap([[float('nan'),0]],[[1,0]])
    def test_valid_history_with_phase_difference(self):
        r=self.runverify();self.assertEqual(r['decision'],'MATCH_SIGNED_HISTORY');self.assertAlmostEqual(r['overlaps'][0],1)
    def test_zero_overlap_matching_history(self):
        records=copy.deepcopy(self.records)
        records[1]=statement(self.keys[1],'domain-1',self.history,sha(self.original),[[0,0],[1,0]])
        r=self.runverify(records=records);self.assertEqual(r['decision'],'MATCH_SIGNED_HISTORY');self.assertEqual(r['overlaps'],[0.0])
    def test_perfect_overlap_conflicting_history(self):
        h=dict(self.history,tip='competing-tip')
        records=copy.deepcopy(self.records);records[1]=statement(self.keys[1],'domain-1',h,sha(self.original),self.vectors[0])
        r=self.runverify(records=records);self.assertEqual(r['decision'],'HOLD_CONFLICT');self.assertEqual(len(r['claims']),2)
    def test_highwater_conflict(self):
        h=dict(self.history,highwater=5)
        records=copy.deepcopy(self.records);records[1]=statement(self.keys[1],'domain-1',h,sha(self.original),self.vectors[1])
        self.assertEqual(self.runverify(records=records)['decision'],'HOLD_CONFLICT')
    def test_stale_anchor(self):self.assertEqual(self.runverify(anchor=dict(self.history,tip='old'))['decision'],'HOLD_ANCHOR')
    def test_missing_witness(self):self.assertEqual(self.runverify(records=self.records[:1])['decision'],'HOLD_MISSING')
    def test_duplicate_signer(self):
        with self.assertRaises(Refusal):self.runverify(records=[self.records[0],self.records[0]])
    def test_substituted_key(self):
        with self.assertRaises(Refusal):self.runverify(pins={'domain-0':public(self.keys[1]),'domain-1':public(self.keys[0])})
    def test_forged_signature(self):
        records=copy.deepcopy(self.records);records[1]['signature']='00'
        with self.assertRaises(Refusal):self.runverify(records=records)
    def test_altered_coordinates(self):
        records=copy.deepcopy(self.records);records[1]['payload']['coordinates']=[[1,0],[0,0]]
        with self.assertRaises(Refusal):self.runverify(records=records)
    def test_altered_source(self):
        with self.assertRaises(Refusal):self.runverify(original=b'changed')
    def test_invalid_signed_vector(self):
        records=copy.deepcopy(self.records);records[1]=statement(self.keys[1],'domain-1',self.history,sha(self.original),[[0,0],[0,0]])
        with self.assertRaises(Refusal):self.runverify(records=records)
    def test_reject_bool_highwater(self):
        records=copy.deepcopy(self.records);h=dict(self.history,highwater=True)
        records[1]=statement(self.keys[1],'domain-1',h,sha(self.original),self.vectors[1])
        with self.assertRaises(Refusal):self.runverify(records=records)
    def test_original_records_unchanged(self):
        before=copy.deepcopy(self.records);self.runverify();self.assertEqual(before,self.records)

if __name__=='__main__':unittest.main()