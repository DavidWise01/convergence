"""SELF-BOUND-039: pinned signer succession and witness verification prototype.
This test model does NOT prove independent witness data acquisition or durable custody.
Run python -m unittest research/brace/self_bound_039.py -v
"""
import hashlib, json, unittest, copy
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class QualificationError(ValueError): pass
def enc(data): return json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def hash_of(data): return hashlib.sha256(enc(data)).hexdigest()
def pub(k): return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
def sign(k,obj): return k.sign(enc(obj)).hex()
def check(key,obj,sig):
    try: Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(sig),enc(obj))
    except Exception as exc: raise QualificationError('signature invalid') from exc

def issue_successor(parent_tip,highwater,epoch,old_key_id,old_key,new_key_id,new_key,challenge):
    payload={'protocol':'SELF-BOUND-039/1','parent_tip':parent_tip,'highwater':highwater,
             'epoch':epoch,'old_key_id':old_key_id,'new_key_id':new_key_id,
             'new_key':pub(new_key),'challenge':challenge}
    return {'payload':payload,'old_signature':sign(old_key,payload),'new_signature':sign(new_key,payload)}

def witness_receipt(source_digest,tip,epoch,domain,witness_key_id,witness_key,acquisition):
    payload={'source_digest':source_digest,'tip':tip,'epoch':epoch,
             'domain':domain,'witness_key_id':witness_key_id,'acquisition':acquisition}
    return {'payload':payload,'signature':sign(witness_key,payload)}

def verify_succession(record,enrolled,expected_parent,expected_highwater,expected_epoch,available_challenges):
    if not isinstance(record,dict) or set(record)!={'payload','old_signature','new_signature'}:
        raise QualificationError('succession shape')
    p=record['payload']
    if not isinstance(p,dict) or set(p)!={'protocol','parent_tip','highwater','epoch','old_key_id','new_key_id','new_key','challenge'}:
        raise QualificationError('payload shape')
    if p['protocol']!='SELF-BOUND-039/1':raise QualificationError('protocol')
    if p['parent_tip']!=expected_parent or type(p['highwater']) is not int or p['highwater']!=expected_highwater:
        raise QualificationError('stale predecessor')
    if type(p['epoch']) is not int or p['epoch']!=expected_epoch:raise QualificationError('epoch')
    if p['challenge'] not in available_challenges:raise QualificationError('challenge replay')
    if p['old_key_id'] not in enrolled:raise QualificationError('unknown old key')
    if p['new_key_id'] in enrolled:raise QualificationError('key already enrolled')
    if p['new_key']==enrolled[p['old_key_id']]:raise QualificationError('unchanged successor')
    check(enrolled[p['old_key_id']],p,record['old_signature'])
    check(p['new_key'],p,record['new_signature'])
    return {'accepted_new_key_id':p['new_key_id'],'public_key':p['new_key'],
            'challenge':p['challenge'],'succession_digest':hash_of(record)}

def verify_witnesses(receipts,trust,expected_source,expected_tip,expected_epoch,min_domains=2):
    if type(min_domains) is not int or min_domains<1:raise QualificationError('policy')
    seen_domains=set();seen_acquisitions=set()
    if not isinstance(receipts,list):raise QualificationError('receipts')
    for record in receipts:
        if not isinstance(record,dict) or set(record)!={'payload','signature'}:
            raise QualificationError('receipt shape')
        p=record['payload']
        if not isinstance(p,dict) or set(p)!={'source_digest','tip','epoch','domain','witness_key_id','acquisition'}:
            raise QualificationError('witness payload')
        if p['source_digest']!=expected_source or p['tip']!=expected_tip or p['epoch']!=expected_epoch:
            raise QualificationError('source mismatch')
        if p['domain'] in seen_domains:raise QualificationError('duplicate domain')
        acquisition=p['acquisition']
        if not isinstance(acquisition,str) or not acquisition or acquisition in seen_acquisitions:
            raise QualificationError('dependent acquisition label')
        key=trust.get((p['domain'],p['witness_key_id']))
        if key is None:raise QualificationError('untrusted witness')
        check(key,p,record['signature'])
        seen_domains.add(p['domain']);seen_acquisitions.add(acquisition)
    if len(seen_domains)<min_domains:raise QualificationError('insufficient witnesses')
    return {'verified_domain_signatures':len(seen_domains),
            'independent_acquisition':'NOT ESTABLISHED BY RECEIPT LABELS'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.a=Ed25519PrivateKey.generate();self.b=Ed25519PrivateKey.generate()
        self.w1=Ed25519PrivateKey.generate();self.w2=Ed25519PrivateKey.generate()
        self.enrolled={'root':pub(self.a)}
        self.r=issue_successor('tip0',4,5,'root',self.a,'next',self.b,'one-use')
        self.receipts=[witness_receipt('digest','tip0',5,'A','a',self.w1,'source-A'),
                       witness_receipt('digest','tip0',5,'B','b',self.w2,'source-B')]
        self.trust={('A','a'):pub(self.w1),('B','b'):pub(self.w2)}
    def verify(self,r=None,**kw):
        return verify_succession(self.r if r is None else r,self.enrolled,'tip0',4,5,kw.get('challenges',{'one-use'}))
    def witnesses(self,r=None,**kw):
        return verify_witnesses(self.receipts if r is None else r,self.trust,'digest','tip0',5,kw.get('min_domains',2))
    def test_succession(self):self.assertEqual(self.verify()['accepted_new_key_id'],'next')
    def test_replayed_challenge(self):
        with self.assertRaises(QualificationError):self.verify(challenges=set())
    def test_stale_tip(self):
        with self.assertRaises(QualificationError):verify_succession(self.r,self.enrolled,'stale',4,5,{'one-use'})
    def test_wrong_highwater(self):
        with self.assertRaises(QualificationError):verify_succession(self.r,self.enrolled,'tip0',3,5,{'one-use'})
    def test_wrong_epoch(self):
        with self.assertRaises(QualificationError):verify_succession(self.r,self.enrolled,'tip0',4,6,{'one-use'})
    def test_old_key_substitution(self):
        with self.assertRaises(QualificationError):verify_succession(self.r,{'root':pub(self.b)},'tip0',4,5,{'one-use'})
    def test_new_key_substitution(self):
        r=copy.deepcopy(self.r);r['payload']['new_key']=pub(self.a)
        with self.assertRaises(QualificationError):self.verify(r)
    def test_new_signature_substitution(self):
        r=copy.deepcopy(self.r);r['new_signature']=r['old_signature']
        with self.assertRaises(QualificationError):self.verify(r)
    def test_valid_witnesses(self):self.assertEqual(self.witnesses()['verified_domain_signatures'],2)
    def test_duplicate_domain(self):
        r=self.receipts+[self.receipts[0]]
        with self.assertRaises(QualificationError):self.witnesses(r)
    def test_same_acquisition_label(self):
        r=copy.deepcopy(self.receipts);r[1]=witness_receipt('digest','tip0',5,'B','b',self.w2,'source-A')
        with self.assertRaises(QualificationError):self.witnesses(r)
    def test_untrusted_domain(self):
        with self.assertRaises(QualificationError):verify_witnesses(self.receipts,{},'digest','tip0',5)
    def test_forged_witness(self):
        r=copy.deepcopy(self.receipts);r[1]['signature']='00'
        with self.assertRaises(QualificationError):self.witnesses(r)
    def test_wrong_source(self):
        with self.assertRaises(QualificationError):verify_witnesses(self.receipts,self.trust,'other','tip0',5)
    def test_insufficient_domains(self):
        with self.assertRaises(QualificationError):self.witnesses(self.receipts[:1])
    def test_portable_json(self):
        self.assertEqual(self.verify(json.loads(enc(self.r)))['accepted_new_key_id'],'next')
        self.assertEqual(self.witnesses(json.loads(enc(self.receipts)))['verified_domain_signatures'],2)
if __name__=='__main__':unittest.main()
