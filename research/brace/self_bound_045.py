"""SELF-BOUND-045: pinned epoch succession with signed genesis, two-signature handoff.

This local demonstration does not independently enroll keys or anchor highwater.
Run: python -m unittest research/brace/self_bound_045.py -v
"""
import copy
import hashlib
import json
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives import serialization

class Refusal(ValueError):
    pass

def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def digest(o):
    return hashlib.sha256(canonical(o)).hexdigest()

def public(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

def sign(k, o):
    return k.sign(canonical(o)).hex()

def check(pk, o, sig):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pk)).verify(bytes.fromhex(sig), canonical(o))
    except Exception as err:
        raise Refusal('signature invalid') from err

def genesis(k, identity='SELF', tip='GENESIS'):
    p = {'protocol':'SELF-BOUND-045/genesis-v1','identity': identity, 'tip':tip,
         'highwater': 0, 'epoch':0, 'root_key': public(k)}
    return {'payload':p,'signature':sign(k,p)}

def proposal(old, new, accepted, challenge, new_key_id='successor'):
    p = {'protocol':'SELF-BOUND-045/transition-v1', 'identity': accepted['identity'],
         'parent_tip':accepted['tip'], 'highwater':accepted['highwater'],
         'epoch':accepted['epoch']+1, 'successor_key':public(new),
         'successor_key_id':new_key_id, 'challenge':challenge}
    return {'payload':p,'old_signature':sign(old,p),'new_signature':sign(new,p)}

def verify_root(g, trusted_root):
    if not isinstance(g, dict) or set(g)!={'payload','signature'}:
        raise Refusal('genesis schema')
    p=g['payload']
    if (not isinstance(p,dict) or set(p)!={'protocol','identity','tip','highwater','epoch','root_key'}
        or p['protocol']!='SELF-BOUND-045/genesis-v1'
        or p['root_key']!=trusted_root or p['highwater']!=0 or p['epoch']!=0
        or p['tip']!='GENESIS' or not isinstance(p['identity'],str) or not p['identity']):
        raise Refusal('genesis pin mismatch')
    check(trusted_root,p,g['signature'])
    return {'identity':p['identity'],'tip':p['tip'],'highwater':0,'epoch':0,'key':trusted_root}

def adjudicate(g, trusted_root, accepted, candidates, unused, expected_anchor):
    root=verify_root(g,trusted_root)
    if not isinstance(accepted,dict) or set(accepted)!={'identity','tip','highwater','epoch','key'}:
        raise Refusal('accepted shape')
    if accepted['identity']!=root['identity'] or accepted['highwater']<0 or type(accepted['highwater']) is not int:
        raise Refusal('identity/highwater')
    if type(accepted['epoch']) is not int or accepted['epoch']<0:
        raise Refusal('epoch')
    if not isinstance(expected_anchor,dict) or set(expected_anchor)!={'tip','highwater','epoch'}:
        raise Refusal('external anchor shape')
    if any(accepted[k]!=expected_anchor[k] for k in ('tip','highwater','epoch')):
        return {'decision':'HOLD_ANCHOR','state':accepted}
    if not isinstance(candidates,list) or not isinstance(unused,set):
        raise Refusal('candidate inputs')
    if not candidates:
        return {'decision':'HOLD_MISSING','state':accepted}
    qualified=[]
    used_here=set()
    for c in candidates:
        if not isinstance(c,dict) or set(c)!={'payload','old_signature','new_signature'}:
            raise Refusal('candidate shape')
        p=c['payload']
        if not isinstance(p,dict) or set(p)!={'protocol','identity','parent_tip','highwater','epoch','successor_key','successor_key_id','challenge'}:
            raise Refusal('candidate payload')
        if (p['protocol']!='SELF-BOUND-045/transition-v1'
            or p['identity']!=accepted['identity'] or p['parent_tip']!=accepted['tip']
            or type(p['highwater']) is not int or p['highwater']!=accepted['highwater']
            or type(p['epoch']) is not int or p['epoch']!=accepted['epoch']+1):
            raise Refusal('stale/altered succession')
        nonce=p['challenge']
        if not isinstance(nonce,str) or not nonce or nonce not in unused or nonce in used_here:
            raise Refusal('challenge replay')
        if p['successor_key']==accepted['key'] or not isinstance(p['successor_key_id'],str) or not p['successor_key_id']:
            raise Refusal('invalid successor')
        check(accepted['key'],p,c['old_signature'])
        check(p['successor_key'],p,c['new_signature'])
        used_here.add(nonce)
        qualified.append((digest(c),p))
    if len(qualified)>1:
        return {'decision':'HOLD_CONFLICT', 'competing_digests':sorted(x[0] for x in qualified),
                'state':accepted, 'consumed':[]}
    dg,p=qualified[0]
    nxt={'identity':accepted['identity'], 'tip':dg,
         'highwater':accepted['highwater']+1, 'epoch':p['epoch'], 'key':p['successor_key']}
    return {'decision':'QUALIFIED_PROPOSAL','state':nxt,'consumed':[p['challenge']]}

class Tests(unittest.TestCase):
    def setUp(self):
        self.root=Ed25519PrivateKey.generate(); self.nxt=Ed25519PrivateKey.generate()
        self.g=genesis(self.root);self.pk=public(self.root)
        self.accepted=verify_root(self.g,self.pk)
        self.c=proposal(self.root,self.nxt,self.accepted,'nonce-1')
        self.anchor={'tip':'GENESIS','highwater':0,'epoch':0}
    def verify(self,**kw):
        return adjudicate(kw.get('g',self.g),kw.get('pk',self.pk),kw.get('accepted',self.accepted),
                         kw.get('candidates',[self.c]),kw.get('unused',{'nonce-1','nonce-2'}),
                         kw.get('anchor',self.anchor))
    def test_qualified_handoff(self):
        r=self.verify();self.assertEqual((r['decision'],r['state']['epoch'],r['state']['highwater']),('QUALIFIED_PROPOSAL',1,1))
    def test_genesis_trusted_root(self):self.assertEqual(verify_root(self.g,self.pk)['identity'],'SELF')
    def test_bad_genesis_key(self):
        with self.assertRaises(Refusal):self.verify(pk=public(self.nxt))
    def test_genesis_substitution(self):
        g=copy.deepcopy(self.g);g['payload']['tip']='FAKE'
        with self.assertRaises(Refusal):self.verify(g=g)
    def test_stale_external_anchor_holds(self):
        self.assertEqual(self.verify(anchor={'tip':'other','highwater':0,'epoch':0})['decision'],'HOLD_ANCHOR')
    def test_missing_candidate_holds(self):self.assertEqual(self.verify(candidates=[])['decision'],'HOLD_MISSING')
    def test_replayed_challenge(self):
        with self.assertRaises(Refusal):self.verify(unused=set())
    def test_stale_highwater(self):
        c=copy.deepcopy(self.c);c['payload']['highwater']=3
        with self.assertRaises(Refusal):self.verify(candidates=[c])
    def test_wrong_epoch(self):
        c=copy.deepcopy(self.c);c['payload']['epoch']=10
        with self.assertRaises(Refusal):self.verify(candidates=[c])
    def test_fake_old_signature(self):
        c=copy.deepcopy(self.c);c['old_signature']=c['new_signature']
        with self.assertRaises(Refusal):self.verify(candidates=[c])
    def test_fake_new_signature(self):
        c=copy.deepcopy(self.c);c['new_signature']='00'
        with self.assertRaises(Refusal):self.verify(candidates=[c])
    def test_competing_successors_hold(self):
        next2=Ed25519PrivateKey.generate(); c2=proposal(self.root,next2,self.accepted,'nonce-2','second')
        r=self.verify(candidates=[self.c,c2]);self.assertEqual((r['decision'],r['consumed']),('HOLD_CONFLICT',[]))
    def test_duplicate_nonce_rejected(self):
        next2=Ed25519PrivateKey.generate();c2=proposal(self.root,next2,self.accepted,'nonce-1','second')
        with self.assertRaises(Refusal):self.verify(candidates=[self.c,c2])
    def test_json_roundtrip(self):
        c=json.loads(canonical(self.c));self.assertEqual(self.verify(candidates=[c])['decision'],'QUALIFIED_PROPOSAL')
    def test_original_state_unchanged(self):
        original=copy.deepcopy(self.accepted);self.verify();self.assertEqual(self.accepted,original)
    def test_successor_epoch_continuity(self):
        first=self.verify()['state'];new2=Ed25519PrivateKey.generate()
        second=proposal(self.nxt,new2,first,'nonce-2','second')
        r=adjudicate(self.g,self.pk,first,[second],{'nonce-2'},
                     {'tip':first['tip'],'highwater':1,'epoch':1})
        self.assertEqual((r['state']['epoch'],r['state']['highwater']), (2,2))

if __name__=='__main__':unittest.main()
