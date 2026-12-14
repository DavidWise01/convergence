"""SELF-BOUND-061: Josephson phase coherence never grants witness authority.

Only synthetic keys and source bytes: no independent custody or physical measurement.
Run: python -W error::ResourceWarning -m unittest self_bound_061.py -v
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

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')

def digest(v):
    return hashlib.sha256(v).hexdigest()

def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def josephson(phi, ic):
    if type(phi) not in (float, int) or type(ic) not in (float, int) or not math.isfinite(phi) or not math.isfinite(ic) or abs(phi)>1e6 or not 0<ic<=1e6:
        raise Refusal('invalid phase or critical current')
    return ic*math.sin(phi)

def observation(key, domain, source, anchor, phi=0.0, ic=1.0):
    current=josephson(phi,ic)
    payload={'protocol':'SELF-BOUND-061/observation-v1','domain':domain,'source_digest':digest(source),
             'identity':anchor['identity'],'tip':anchor['tip'],'highwater':anchor['highwater'],
             'epoch':anchor['epoch'],'phase':float(phi),'critical_current':float(ic),
             'current':current}
    return {'payload':payload, 'signature':key.sign(canonical(payload)).hex()}

def qualify(records, pinned, source, anchor, min_witnesses=2):
    """Read-only, signed observation qualification. Coherence is informational only."""
    if not isinstance(source,bytes) or not isinstance(anchor,dict) or set(anchor)!={'identity','tip','highwater','epoch'}:
        raise Refusal('source or anchor')
    if type(anchor['highwater']) is not int or anchor['highwater']<0 or type(anchor['epoch']) is not int or anchor['epoch']<0:
        raise Refusal('anchor value')
    if not isinstance(pinned,dict) or not isinstance(records,list) or len(records)<min_witnesses or min_witnesses<2:
        return {'decision':'HOLD_MISSING','claims':[],'external_finality':'HOLD'}
    claims=[]; seen=set(); keys=set(); expected_digest=digest(source)
    for record in records:
        if not isinstance(record,dict) or set(record)!={'payload','signature'} or not isinstance(record['payload'],dict):
            raise Refusal('record schema')
        p=record['payload']
        if set(p)!={'protocol','domain','source_digest','identity','tip','highwater','epoch','phase','critical_current','current'}:
            raise Refusal('payload schema')
        domain=p['domain']
        if not isinstance(domain,str) or not domain or domain in seen or domain not in pinned:
            raise Refusal('duplicate or unpinned domain')
        seen.add(domain)
        key=pinned[domain]
        if not isinstance(key,str) or key in keys:
            raise Refusal('duplicate or invalid signing key')
        keys.add(key)
        if p['protocol']!='SELF-BOUND-061/observation-v1' or p['source_digest']!=expected_digest:
            raise Refusal('protocol or source digest mismatch')
        if type(p['highwater']) is not int or p['highwater']<0 or type(p['epoch']) is not int or p['epoch']<0:
            raise Refusal('invalid history integer')
        recomputed=josephson(p['phase'],p['critical_current'])
        if type(p['current']) not in (int,float) or not math.isfinite(p['current']) or not math.isclose(p['current'],recomputed,abs_tol=1e-12,rel_tol=1e-12):
            raise Refusal('Josephson current mismatch')
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(record['signature']),canonical(p))
        except Exception as exc:
            raise Refusal('signature invalid') from exc
        history={k:p[k] for k in ('identity','tip','highwater','epoch')}
        claims.append({'domain':domain,'history':history,'phase':p['phase'],'current':p['current'],'signature_digest':digest(canonical(record))})
    if len(claims)<min_witnesses:
        return {'decision':'HOLD_MISSING','claims':claims,'external_finality':'HOLD'}
    histories={canonical(c['history']) for c in claims}
    if len(histories)>1:
        return {'decision':'HOLD_CONFLICT','claims':claims,'external_finality':'HOLD'}
    if claims[0]['history']!=anchor:
        return {'decision':'HOLD_ANCHOR','claims':claims,'external_finality':'HOLD'}
    # Even perfect phase coherence is not proof of operator independence.
    return {'decision':'MATCH_SIGNED_HISTORY','claims':claims,'independence':'NOT ESTABLISHED','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.pinned={f'w{i}':pub(k) for i,k in enumerate(self.keys)}
        self.source=b'original synthetic signed genesis bytes'
        self.anchor={'identity':'SELF','tip':'tip-12','highwater':12,'epoch':4}
        self.records=[observation(k,f'w{i}',self.source,self.anchor,phi=i*math.pi/2) for i,k in enumerate(self.keys)]
    def runq(self,**kw):
        return qualify(kw.get('records',self.records),kw.get('pinned',self.pinned),kw.get('source',self.source),kw.get('anchor',self.anchor))
    def test_distinct_phases_matching_history(self):self.assertEqual(self.runq()['decision'],'MATCH_SIGNED_HISTORY')
    def test_perfect_coherence_no_external_finality(self):
        r=[observation(k,f'w{i}',self.source,self.anchor,phi=0.4) for i,k in enumerate(self.keys)]
        v=self.runq(records=r);self.assertEqual((v['decision'],v['independence'],v['external_finality']),('MATCH_SIGNED_HISTORY','NOT ESTABLISHED','HOLD'))
    def test_phase_pi_zero_current(self):self.assertAlmostEqual(josephson(math.pi,2),0,places=12)
    def test_pi_half_max(self):self.assertAlmostEqual(josephson(math.pi/2,3),3)
    def test_negative_phase(self):self.assertAlmostEqual(josephson(-math.pi/2,3),-3)
    def test_nonfinite_phase(self):
        with self.assertRaises(Refusal):josephson(float('nan'),1)
    def test_excessive_phase(self):
        with self.assertRaises(Refusal):josephson(1e9,1)
    def test_invalid_critical_current(self):
        with self.assertRaises(Refusal):josephson(0,0)
    def test_missing_witness(self):self.assertEqual(self.runq(records=self.records[:1])['decision'],'HOLD_MISSING')
    def test_duplicate_witness(self):
        with self.assertRaises(Refusal):self.runq(records=[self.records[0],self.records[0]])
    def test_same_signing_key_two_domains(self):
        p=dict(self.pinned);p['w1']=p['w0']
        with self.assertRaises(Refusal):self.runq(pinned=p)
    def test_substituted_key(self):
        p=dict(self.pinned);p['w0']=pub(Ed25519PrivateKey.generate())
        with self.assertRaises(Refusal):self.runq(pinned=p)
    def test_tampered_phase(self):
        r=copy.deepcopy(self.records);r[0]['payload']['phase']=0.72
        with self.assertRaises(Refusal):self.runq(records=r)
    def test_tampered_current(self):
        r=copy.deepcopy(self.records);r[0]['payload']['current']=99
        with self.assertRaises(Refusal):self.runq(records=r)
    def test_altered_source(self):
        with self.assertRaises(Refusal):self.runq(source=b'substituted')
    def test_forged_signature(self):
        r=copy.deepcopy(self.records);r[0]['signature']='00'
        with self.assertRaises(Refusal):self.runq(records=r)
    def test_signed_conflicting_tips_even_at_same_phase(self):
        other=dict(self.anchor);other['tip']='fork'
        r=[observation(self.keys[0],'w0',self.source,self.anchor,phi=.1),observation(self.keys[1],'w1',self.source,other,phi=.1)]
        v=self.runq(records=r);self.assertEqual((v['decision'],len(v['claims'])),('HOLD_CONFLICT',2))
    def test_signed_conflicting_highwater(self):
        other=dict(self.anchor);other['highwater']=13
        r=[self.records[0],observation(self.keys[1],'w1',self.source,other)]
        self.assertEqual(self.runq(records=r)['decision'],'HOLD_CONFLICT')
    def test_stale_anchor(self):
        other=dict(self.anchor);other['highwater']=11
        self.assertEqual(self.runq(anchor=other)['decision'],'HOLD_ANCHOR')
    def test_record_input_unchanged(self):
        before=copy.deepcopy(self.records);self.runq();self.assertEqual(before,self.records)

if __name__=='__main__':unittest.main()