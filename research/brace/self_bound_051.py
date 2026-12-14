"""SELF-BOUND-051: offline authenticated origin-enrollment test model.

Pinned root keys and operator independence remain external assumptions.
Run: python -m unittest /mnt/data/self_bound_051.py -v
"""
import json, hashlib, unittest, copy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError): pass

def encode(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(x): return hashlib.sha256(encode(x)).hexdigest()
def pub(k): return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
def sign(k,p): return k.sign(encode(p)).hex()
def check(pk,p,sig):
    try: Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(sig),encode(p))
    except Exception as e: raise Refusal('signature failure') from e

def enrollment(root,operator,domain,endpoint,issuer,epoch,original_digest):
    p={'protocol':'SELF-BOUND-051/enrollment-v1','domain':domain,'endpoint':endpoint,
       'issuer_key':pub(issuer),'epoch':epoch,'source_digest':original_digest}
    return {'payload':p,'signature':sign(root,p)}

def observation(issuer,domain,endpoint,epoch,original_digest,tip,highwater):
    p={'protocol':'SELF-BOUND-051/observation-v1','domain':domain,'endpoint':endpoint,
       'epoch':epoch,'source_digest':original_digest,'tip':tip,'highwater':highwater}
    return {'payload':p,'signature':sign(issuer,p)}

def qualify(enrollments,observations,pinned_roots,original,expected_anchor,revoked=None,min_domains=2):
    """Pure verifier; no live fetch or independent governance verification."""
    revoked=set() if revoked is None else revoked
    if not isinstance(original,bytes): raise Refusal('source bytes missing')
    if not isinstance(enrollments,list) or not isinstance(observations,list) or type(min_domains)!=int or min_domains<2: raise Refusal('bad inputs')
    if not isinstance(expected_anchor,dict) or set(expected_anchor)!={'tip','highwater'}: raise Refusal('anchor shape')
    expected_source=hashlib.sha256(original).hexdigest()
    ens={}; origins=set()
    for e in enrollments:
        if not isinstance(e,dict) or set(e)!={'payload','signature'}:raise Refusal('enrollment shape')
        p=e['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','endpoint','issuer_key','epoch','source_digest'}:raise Refusal('enrollment fields')
        d=p['domain']; root=pinned_roots.get(d)
        if not isinstance(root,str) or not root:raise Refusal('untrusted root')
        if p['protocol']!='SELF-BOUND-051/enrollment-v1' or not isinstance(p['endpoint'],str) or not p['endpoint'] or type(p['epoch'])!=int or p['epoch']<0:raise Refusal('enrollment invalid')
        if d in ens or p['endpoint'] in origins:raise Refusal('duplicate domain/endpoint')
        if p['source_digest']!=expected_source:raise Refusal('enrolled source mismatch')
        if (d,p['epoch']) in revoked:raise Refusal('revoked epoch')
        check(root,p,e['signature'])
        ens[d]=p;origins.add(p['endpoint'])
    if len(ens)<min_domains:return {'decision':'HOLD_MISSING_ENROLLMENT'}
    claims={}; proof=[]
    for r in observations:
        if not isinstance(r,dict) or set(r)!={'payload','signature'}:raise Refusal('observation shape')
        p=r['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','domain','endpoint','epoch','source_digest','tip','highwater'}:raise Refusal('observation fields')
        d=p['domain'];e=ens.get(d)
        if e is None:raise Refusal('unenrolled observer')
        if d in claims:raise Refusal('duplicate observation')
        if p['protocol']!='SELF-BOUND-051/observation-v1' or p['endpoint']!=e['endpoint'] or type(p['epoch'])!=int or p['epoch']!=e['epoch']:raise Refusal('wrong scope/epoch')
        if type(p['highwater'])!=int or p['highwater']<0 or not isinstance(p['tip'],str) or not p['tip']:raise Refusal('invalid checkpoint')
        if p['source_digest']!=expected_source:raise Refusal('source substitution')
        check(e['issuer_key'],p,r['signature'])
        claims[d]=p;proof.append({'domain':d,'digest':digest(r),'claim':copy.deepcopy(p)})
    if len(claims)<min_domains:return {'decision':'HOLD_MISSING_OBSERVATION','claims':proof}
    distinct={(p['tip'],p['highwater']) for p in claims.values()}
    if len(distinct)>1:return {'decision':'HOLD_CONFLICT','claims':proof}
    tip,hw=next(iter(distinct))
    if (tip,hw)!=(expected_anchor['tip'],expected_anchor['highwater']):return {'decision':'HOLD_ANCHOR','claims':proof}
    return {'decision':'QUALIFIED_MATCH','claims':proof,'independent_operators':'NOT PROVEN','external_finality':'HOLD'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.original=b'synthetic original bytes, generation 52'
        self.source=hashlib.sha256(self.original).hexdigest()
        self.roots=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.issuers=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
        self.domains=['A','B'];self.endpoints=['https://example-a.invalid/original','https://example-b.invalid/original']
        self.pinned={d:pub(self.roots[i]) for i,d in enumerate(self.domains)}
        self.e=[enrollment(self.roots[i],None,self.domains[i],self.endpoints[i],self.issuers[i],3,self.source) for i in range(2)]
        self.o=[observation(self.issuers[i],self.domains[i],self.endpoints[i],3,self.source,'tip-9',9) for i in range(2)]
        self.anchor={'tip':'tip-9','highwater':9}
    def verify(self,**kw):return qualify(kw.get('e',self.e),kw.get('o',self.o),kw.get('roots',self.pinned),kw.get('original',self.original),kw.get('anchor',self.anchor),kw.get('revoked',set()))
    def test_match(self):self.assertEqual(self.verify()['decision'],'QUALIFIED_MATCH')
    def test_json_roundtrip(self):self.assertEqual(self.verify(e=json.loads(encode(self.e)),o=json.loads(encode(self.o)))['decision'],'QUALIFIED_MATCH')
    def test_untrusted_root(self):
        with self.assertRaises(Refusal):self.verify(roots={})
    def test_substituted_root(self):
        with self.assertRaises(Refusal):self.verify(roots={'A':pub(self.issuers[0]),'B':pub(self.roots[1])})
    def test_tampered_enrollment(self):
        e=copy.deepcopy(self.e);e[0]['payload']['endpoint']='other'
        with self.assertRaises(Refusal):self.verify(e=e)
    def test_duplicate_domain(self):
        with self.assertRaises(Refusal):self.verify(e=self.e+[self.e[0]])
    def test_duplicate_endpoint(self):
        e=copy.deepcopy(self.e);e[1]=enrollment(self.roots[1],None,'B',self.endpoints[0],self.issuers[1],3,self.source)
        with self.assertRaises(Refusal):self.verify(e=e)
    def test_revoked_epoch(self):
        with self.assertRaises(Refusal):self.verify(revoked={('B',3)})
    def test_stale_epoch(self):
        o=copy.deepcopy(self.o);o[0]['payload']['epoch']=2
        with self.assertRaises(Refusal):self.verify(o=o)
    def test_bad_observer_signature(self):
        o=copy.deepcopy(self.o);o[0]['signature']='00'
        with self.assertRaises(Refusal):self.verify(o=o)
    def test_source_substitution(self):
        with self.assertRaises(Refusal):self.verify(original=b'altered')
    def test_fork_hold(self):
        o=copy.deepcopy(self.o);o[1]=observation(self.issuers[1],'B',self.endpoints[1],3,self.source,'other',9)
        r=self.verify(o=o);self.assertEqual(r['decision'],'HOLD_CONFLICT');self.assertEqual(len(r['claims']),2)
    def test_anchor_hold(self):self.assertEqual(self.verify(anchor={'tip':'old','highwater':9})['decision'],'HOLD_ANCHOR')
    def test_missing_observation(self):self.assertEqual(self.verify(o=self.o[:1])['decision'],'HOLD_MISSING_OBSERVATION')
    def test_missing_enrollment(self):self.assertEqual(self.verify(e=self.e[:1])['decision'],'HOLD_MISSING_ENROLLMENT')
    def test_duplicate_observation(self):
        with self.assertRaises(Refusal):self.verify(o=self.o+[self.o[0]])

if __name__=='__main__':unittest.main()