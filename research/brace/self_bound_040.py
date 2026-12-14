"""SELF-BOUND-040: independently configured witness pins and successor HOLD.
The code verifies supplied signed records, NOT live independent acquisition.
"""
import json,hashlib,copy,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
class Error(ValueError):pass
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(v):return hashlib.sha256(enc(v)).hexdigest()
def keypub(k):return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
def sign(k,p):return k.sign(enc(p)).hex()
def check(pub,p,sig):
    try:Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub)).verify(bytes.fromhex(sig),enc(p))
    except Exception as e:raise Error('invalid signature') from e
def acquire(domain,key_id,key,endpoint,original,tip,highwater):
    p={'domain':domain,'key_id':key_id,'endpoint':endpoint,'source_sha256':hashlib.sha256(original).hexdigest(),'tip':tip,'highwater':highwater}
    return {'payload':p,'signature':sign(key,p)}
def succeed(tip,highwater,epoch,challenge,old_id,old,new_id,new):
    p={'protocol':'SELF-BOUND-040/1','parent_tip':tip,'highwater':highwater,'epoch':epoch,'challenge':challenge,'old_key_id':old_id,'new_key_id':new_id,'new_key':keypub(new)}
    return {'payload':p,'old_signature':sign(old,p),'new_signature':sign(new,p)}
def verify(acquisitions,successors,pins,issuers,source_digest,tip,highwater,epoch,unused,required=2):
    if type(highwater)!=int or highwater<0 or type(epoch)!=int or type(required)!=int or required<2:raise Error('invalid policy')
    if not isinstance(acquisitions,list) or not isinstance(successors,list):raise Error('invalid container')
    domains=set();endpoints=set()
    for r in acquisitions:
        if not isinstance(r,dict) or set(r)!={'payload','signature'}:raise Error('receipt structure')
        p=r['payload']
        if not isinstance(p,dict) or set(p)!={'domain','key_id','endpoint','source_sha256','tip','highwater'}:raise Error('receipt schema')
        cfg=pins.get(p['domain'])
        if cfg is None or p['key_id']!=cfg['key_id'] or p['endpoint']!=cfg['endpoint']:raise Error('untrusted source')
        if p['domain'] in domains or p['endpoint'] in endpoints:raise Error('duplicate source')
        if p['source_sha256']!=source_digest or p['tip']!=tip or type(p['highwater'])!=int or p['highwater']!=highwater:raise Error('source mismatch')
        check(cfg['public_key'],p,r['signature'])
        domains.add(p['domain']);endpoints.add(p['endpoint'])
    if len(domains)<required:return {'decision':'HOLD','reason':'insufficient pinned sources'}
    if not successors:return {'decision':'HOLD','reason':'missing successor'}
    used=set();candidates=[]
    for r in successors:
        if not isinstance(r,dict) or set(r)!={'payload','old_signature','new_signature'}:raise Error('successor structure')
        p=r['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','parent_tip','highwater','epoch','challenge','old_key_id','new_key_id','new_key'}:raise Error('successor schema')
        if p['protocol']!='SELF-BOUND-040/1' or p['parent_tip']!=tip or type(p['highwater'])!=int or p['highwater']!=highwater or type(p['epoch'])!=int or p['epoch']!=epoch:raise Error('stale successor')
        c=p['challenge']
        if not isinstance(c,str) or not c or c not in unused or c in used:raise Error('replayed challenge')
        if p['old_key_id'] not in issuers or p['new_key_id'] in issuers or p['new_key']==issuers[p['old_key_id']]:raise Error('invalid authority')
        check(issuers[p['old_key_id']],p,r['old_signature']);check(p['new_key'],p,r['new_signature'])
        used.add(c);candidates.append(sha(r))
    if len(candidates)>1:return {'decision':'HOLD','reason':'competing qualified successors','count':len(candidates)}
    return {'decision':'QUALIFIED_PROPOSAL','candidate_digest':candidates[0],'domains':len(domains),'independent_acquisition':'NOT PROVED'}
class Tests(unittest.TestCase):
    def setUp(self):
        self.old=Ed25519PrivateKey.generate();self.new=Ed25519PrivateKey.generate();self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.raw=b'original ledger';self.h=hashlib.sha256(self.raw).hexdigest();self.issuers={'root':keypub(self.old)}
        self.pins={'A':{'key_id':'a','public_key':keypub(self.a),'endpoint':'pin://A/original'},'B':{'key_id':'b','public_key':keypub(self.b),'endpoint':'pin://B/original'}}
        self.w=[acquire('A','a',self.a,'pin://A/original',self.raw,'t9',9),acquire('B','b',self.b,'pin://B/original',self.raw,'t9',9)]
        self.s=[succeed('t9',9,4,'c1','root',self.old,'next',self.new)]
    def runv(self,w=None,s=None,**kwargs):
        return verify(self.w if w is None else w,self.s if s is None else s,kwargs.get('pins',self.pins),kwargs.get('issuers',self.issuers),kwargs.get('source',self.h),kwargs.get('tip','t9'),kwargs.get('highwater',9),kwargs.get('epoch',4),kwargs.get('unused',{'c1','c2'}))
    def test_valid(self):self.assertEqual(self.runv()['decision'],'QUALIFIED_PROPOSAL')
    def test_json_roundtrip(self):self.assertEqual(self.runv(json.loads(enc(self.w)),json.loads(enc(self.s)))['decision'],'QUALIFIED_PROPOSAL')
    def test_missing_witness(self):self.assertEqual(self.runv(w=self.w[:1])['decision'],'HOLD')
    def test_missing_successor(self):self.assertEqual(self.runv(s=[])['decision'],'HOLD')
    def test_untrusted_domain(self):
        with self.assertRaises(Error):self.runv(pins={})
    def test_bad_endpoint(self):
        w=copy.deepcopy(self.w);w[0]['payload']['endpoint']='elsewhere'
        with self.assertRaises(Error):self.runv(w=w)
    def test_duplicate_domain(self):
        with self.assertRaises(Error):self.runv(w=self.w+[self.w[0]])
    def test_wrong_source(self):
        with self.assertRaises(Error):self.runv(source='0'*64)
    def test_substituted_witness(self):
        pins=copy.deepcopy(self.pins);pins['A']['public_key']=keypub(self.old)
        with self.assertRaises(Error):self.runv(pins=pins)
    def test_modified_acquisition(self):
        w=copy.deepcopy(self.w);w[0]['payload']['highwater']=10
        with self.assertRaises(Error):self.runv(w=w)
    def test_stale_tip(self):
        with self.assertRaises(Error):self.runv(tip='other')
    def test_wrong_epoch(self):
        with self.assertRaises(Error):self.runv(epoch=5)
    def test_replayed_challenge(self):
        with self.assertRaises(Error):self.runv(unused=set())
    def test_forged_successor(self):
        s=copy.deepcopy(self.s);s[0]['new_signature']='00'
        with self.assertRaises(Error):self.runv(s=s)
    def test_competing_successors(self):
        other=Ed25519PrivateKey.generate()
        s=self.s+[succeed('t9',9,4,'c2','root',self.old,'other',other)]
        self.assertEqual(self.runv(s=s)['decision'],'HOLD')
    def test_repeated_challenge(self):
        other=Ed25519PrivateKey.generate()
        s=self.s+[succeed('t9',9,4,'c1','root',self.old,'other',other)]
        with self.assertRaises(Error):self.runv(s=s)
if __name__=='__main__':unittest.main()
