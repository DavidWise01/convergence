"""SELF-BOUND-038 — signed, anchored portable history prototype.

Trusted issuer/witness public keys and optional anchor are supplied separately
from the bundle. Signatures authenticate enrolled keys, not independent custody.
Run: python -m unittest research/brace/self_bound_038.py -v
"""
import copy
import hashlib
import json
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class VerificationError(ValueError): pass

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def public_hex(priv):
    return priv.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()

def make_history(events,origin='SELF'):
    state={'identity':origin,'value':0,'resource':100,'ordinal':0,'tip':'GENESIS'}
    genesis=copy.deepcopy(state); receipts=[]; nonces=set()
    for e in events:
        if not isinstance(e,dict) or set(e)!={'delta','gain','cost','loss','nonce'}:
            raise VerificationError('event schema')
        if any(type(e[k]) is not int for k in ('delta','gain','cost','loss')):
            raise VerificationError('invalid integer')
        if min(e['gain'],e['cost'],e['loss'])<0:
            raise VerificationError('negative flow')
        nonce=e['nonce']
        if not isinstance(nonce,str) or not nonce or nonce in nonces:
            raise VerificationError('duplicate nonce')
        r=state['resource']+e['gain']-e['cost']-e['loss']
        if r<0: raise VerificationError('resource deficit')
        nxt={'identity':origin,'value':state['value']+e['delta'],'resource':r,'ordinal':state['ordinal']+1}
        p={'parent':state['tip'],'event':copy.deepcopy(e),'state_digest':digest(nxt),'ordinal':nxt['ordinal']}
        tip=digest(p);receipts.append({'payload':p,'digest':tip})
        state={**nxt,'tip':tip};nonces.add(nonce)
    return {'genesis':genesis,'accepted':state,'receipts':receipts}

def sign_bundle(history,issuer_id,issuer_key,witnesses):
    base={'format':'SELF-BOUND-038/1','issuer':issuer_id,'history':copy.deepcopy(history)}
    signed=digest(base)
    bundle={**base,'signed_digest':signed,'issuer_signature':issuer_key.sign(bytes.fromhex(signed)).hex(),'witnesses':[]}
    for domain,key_id,key in witnesses:
        payload={'domain':domain,'key_id':key_id,'signed_digest':signed}
        bundle['witnesses'].append({**payload,'signature':key.sign(canonical(payload)).hex()})
    return bundle

def validate_history(h):
    if not isinstance(h,dict) or set(h)!={'genesis','accepted','receipts'}:
        raise VerificationError('history shape')
    g=h['genesis']
    if not isinstance(g,dict) or set(g)!={'identity','value','resource','ordinal','tip'} or g['ordinal']!=0 or g['tip']!='GENESIS':
        raise VerificationError('genesis invalid')
    if not isinstance(g['identity'],str) or not g['identity'] or any(type(g[k]) is not int for k in ('value','resource','ordinal')) or g['resource']<0:
        raise VerificationError('genesis invalid')
    if not isinstance(h['receipts'],list):
        raise VerificationError('receipts invalid')
    state=copy.deepcopy(g);nonces=set()
    for item in h['receipts']:
        if not isinstance(item,dict) or set(item)!={'payload','digest'}:
            raise VerificationError('receipt shape')
        p=item['payload']
        if not isinstance(p,dict) or set(p)!={'parent','event','state_digest','ordinal'}:
            raise VerificationError('receipt payload')
        e=p['event']
        if not isinstance(e,dict) or set(e)!={'delta','gain','cost','loss','nonce'}:
            raise VerificationError('event shape')
        if any(type(e[k]) is not int for k in ('delta','gain','cost','loss')) or min(e['gain'],e['cost'],e['loss'])<0:
            raise VerificationError('event numbers')
        nonce=e['nonce']
        if not isinstance(nonce,str) or not nonce or nonce in nonces:
            raise VerificationError('nonce replay')
        resource=state['resource']+e['gain']-e['cost']-e['loss']
        if resource<0: raise VerificationError('resource deficit')
        nxt={'identity':state['identity'],'value':state['value']+e['delta'],'resource':resource,'ordinal':state['ordinal']+1}
        if p['parent']!=state['tip'] or type(p['ordinal']) is not int or p['ordinal']!=nxt['ordinal'] or p['state_digest']!=digest(nxt) or item['digest']!=digest(p):
            raise VerificationError('historical commitment mismatch')
        state={**nxt,'tip':item['digest']};nonces.add(nonce)
    if state!=h['accepted']: raise VerificationError('accepted mismatch')
    return state

def signature_check(key_hex,sig_hex,payload):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex)).verify(bytes.fromhex(sig_hex),payload)
    except Exception as exc:
        raise VerificationError('signature invalid') from exc

def verify_bundle(bundle,trusted_issuers,trusted_witnesses,required_witnesses=2,anchored_tip=None):
    """Trust registries and anchor must be independently provisioned."""
    if not isinstance(bundle,dict) or set(bundle)!={'format','issuer','history','signed_digest','issuer_signature','witnesses'}:
        raise VerificationError('bundle shape')
    if bundle['format']!='SELF-BOUND-038/1':raise VerificationError('format')
    issuer=bundle['issuer']
    if issuer not in trusted_issuers:raise VerificationError('unknown issuer')
    base={k:bundle[k] for k in ('format','issuer','history')}
    if digest(base)!=bundle['signed_digest']:raise VerificationError('digest mismatch')
    signature_check(trusted_issuers[issuer],bundle['issuer_signature'],bytes.fromhex(bundle['signed_digest']))
    state=validate_history(bundle['history'])
    if anchored_tip is not None and anchored_tip!=state['tip']:
        raise VerificationError('external anchor mismatch')
    if type(required_witnesses) is not int or required_witnesses<0:
        raise VerificationError('policy')
    if not isinstance(bundle['witnesses'],list):raise VerificationError('witness shape')
    seen=set()
    for w in bundle['witnesses']:
        if not isinstance(w,dict) or set(w)!={'domain','key_id','signed_digest','signature'}:
            raise VerificationError('witness schema')
        domain=w['domain'];key_id=w['key_id']
        if domain in seen:raise VerificationError('duplicate witness domain')
        if (domain,key_id) not in trusted_witnesses:raise VerificationError('untrusted witness')
        if w['signed_digest']!=bundle['signed_digest']:raise VerificationError('witness on other manifest')
        payload={k:w[k] for k in ('domain','key_id','signed_digest')}
        signature_check(trusted_witnesses[(domain,key_id)],w['signature'],canonical(payload))
        seen.add(domain)
    if len(seen)<required_witnesses:raise VerificationError('insufficient independent domains')
    return {'integrity':'PASS','issuer_authenticity':'PASS','witness_domain_signatures':len(seen),
            'accepted_tip':state['tip'],'limit':'signed domains do not prove independent acquisition or durability'}

class Qualification(unittest.TestCase):
    def setUp(self):
        self.i=Ed25519PrivateKey.generate();self.w1=Ed25519PrivateKey.generate();self.w2=Ed25519PrivateKey.generate()
        self.issuers={'issuer':public_hex(self.i)}
        self.witnesses={('domain-a','a'):public_hex(self.w1),('domain-b','b'):public_hex(self.w2)}
        self.history=make_history([{'delta':2,'gain':20,'cost':10,'loss':1,'nonce':'n1'}])
        self.b=sign_bundle(self.history,'issuer',self.i,[('domain-a','a',self.w1),('domain-b','b',self.w2)])
    def verify(self,b=None,**kw):return verify_bundle(self.b if b is None else b,self.issuers,self.witnesses,**kw)
    def corrupted(self,modifier):
        b=copy.deepcopy(self.b);modifier(b)
        with self.assertRaises(VerificationError):self.verify(b)
    def test_valid_signature(self):self.assertEqual(self.verify()['integrity'],'PASS')
    def test_json_portable(self):self.assertEqual(self.verify(json.loads(canonical(self.b))),self.verify())
    def test_anchor_match(self):self.assertEqual(self.verify(anchored_tip=self.history['accepted']['tip'])['integrity'],'PASS')
    def test_anchor_mismatch(self):
        with self.assertRaises(VerificationError):self.verify(anchored_tip='wrong')
    def test_issuer_substitution(self):
        with self.assertRaises(VerificationError):
            verify_bundle(self.b,{'issuer':public_hex(Ed25519PrivateKey.generate())},self.witnesses)
    def test_unknown_issuer(self):
        with self.assertRaises(VerificationError):verify_bundle(self.b,{},self.witnesses)
    def test_tampered_history(self):self.corrupted(lambda b:b['history']['accepted'].__setitem__('value',900))
    def test_rehash_without_signature(self):
        def tamper(b):
            b['history']['accepted']['value']=900
            b['signed_digest']=digest({k:b[k] for k in ('format','issuer','history')})
        self.corrupted(tamper)
    def test_duplicate_witness_domain(self):self.corrupted(lambda b:b['witnesses'].append(copy.deepcopy(b['witnesses'][0])))
    def test_forged_witness_signature(self):self.corrupted(lambda b:b['witnesses'][0].__setitem__('signature','00'))
    def test_mismatched_witness_manifest(self):self.corrupted(lambda b:b['witnesses'][0].__setitem__('signed_digest','a'*64))
    def test_untrusted_witness(self):
        with self.assertRaises(VerificationError):verify_bundle(self.b,self.issuers,{})
    def test_insufficient_witnesses(self):
        b=copy.deepcopy(self.b);b['witnesses'].pop()
        with self.assertRaises(VerificationError):self.verify(b)
    def test_replayed_nonce(self):
        e={'delta':1,'gain':2,'cost':1,'loss':0,'nonce':'n1'}
        with self.assertRaises(VerificationError):make_history([e,e])
    def test_history_fork(self):
        h=copy.deepcopy(self.history);h['receipts'][0]['payload']['parent']='BAD'
        with self.assertRaises(VerificationError):validate_history(h)
    def test_resource_deficit(self):
        with self.assertRaises(VerificationError):
            make_history([{'delta':1,'gain':0,'cost':500,'loss':0,'nonce':'x'}])

if __name__=='__main__':unittest.main()
