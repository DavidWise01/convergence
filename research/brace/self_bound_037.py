"""SELF-BOUND-037: portable integrity-only proof bundles; not authenticated custody."""
import copy
import hashlib
import json
import unittest

class ProofError(ValueError):
    pass

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def sha(obj):
    return hashlib.sha256(encode(obj)).hexdigest()

def create_bundle(events,identity='SELF',initial_state=4,initial_resource=100):
    if not isinstance(identity,str) or not identity: raise ProofError('invalid identity')
    if type(initial_state) is not int or type(initial_resource) is not int or initial_resource<0:
        raise ProofError('invalid genesis state')
    origin={'identity':identity,'state':initial_state,'resource':initial_resource,'ordinal':0,'tip':'GENESIS'}
    state=copy.deepcopy(origin)
    receipts=[]
    nonces=set()
    for event in events:
        if not isinstance(event,dict) or set(event)!={'delta','gain','cost','loss','nonce'}:
            raise ProofError('invalid event')
        if any(type(event[k]) is not int for k in ('delta','gain','cost','loss')):
            raise ProofError('invalid event number')
        if min(event['gain'],event['cost'],event['loss'])<0: raise ProofError('negative flows')
        nonce=event['nonce']
        if not isinstance(nonce,str) or not nonce or nonce in nonces: raise ProofError('replayed nonce')
        resource=state['resource']+event['gain']-event['cost']-event['loss']
        if resource<0: raise ProofError('negative resource')
        nxt={'identity':identity,'state':state['state']+event['delta'],'resource':resource,'ordinal':state['ordinal']+1}
        receipt={'ordinal':nxt['ordinal'],'parent':state['tip'],'nonce':nonce,'state_digest':sha(nxt)}
        digest=sha(receipt)
        receipts.append({'event':copy.deepcopy(event),'receipt':receipt,'digest':digest})
        state={**nxt,'tip':digest}
        nonces.add(nonce)
    body={'format':'SELF-BOUND-037/1','genesis':origin,'accepted':state,'receipts':receipts}
    return {**body,'manifest_digest':sha(body)}

def verify_bundle(bundle):
    """Read-only consistency check; supplied bundle has no authenticated external root."""
    if not isinstance(bundle,dict) or set(bundle)!={'format','genesis','accepted','receipts','manifest_digest'}:
        raise ProofError('bundle structure mismatch')
    if bundle['format']!='SELF-BOUND-037/1': raise ProofError('unsupported format')
    body={k:bundle[k] for k in ('format','genesis','accepted','receipts')}
    if sha(body)!=bundle['manifest_digest']: raise ProofError('manifest mismatch')
    genesis=bundle['genesis']
    if not isinstance(genesis,dict) or set(genesis)!={'identity','state','resource','ordinal','tip'}:
        raise ProofError('invalid genesis')
    if genesis['ordinal']!=0 or genesis['tip']!='GENESIS': raise ProofError('invalid genesis origin')
    if not isinstance(genesis['identity'],str) or not genesis['identity']: raise ProofError('invalid identity')
    if any(type(genesis[x]) is not int for x in ('state','resource')) or genesis['resource']<0:
        raise ProofError('invalid genesis values')
    if not isinstance(bundle['receipts'],list): raise ProofError('invalid receipt list')
    state=copy.deepcopy(genesis)
    seen=set()
    for item in bundle['receipts']:
        if not isinstance(item,dict) or set(item)!={'event','receipt','digest'}:
            raise ProofError('invalid receipt structure')
        e=item['event']
        if not isinstance(e,dict) or set(e)!={'delta','gain','cost','loss','nonce'}:
            raise ProofError('invalid event')
        if any(type(e[k]) is not int for k in ('delta','gain','cost','loss')):
            raise ProofError('invalid number')
        if min(e['gain'],e['cost'],e['loss'])<0: raise ProofError('negative resource flow')
        nonce=e['nonce']
        if not isinstance(nonce,str) or not nonce or nonce in seen: raise ProofError('duplicate nonce')
        resource=state['resource']+e['gain']-e['cost']-e['loss']
        if resource<0: raise ProofError('resource deficit')
        nxt={'identity':state['identity'],'state':state['state']+e['delta'],'resource':resource,'ordinal':state['ordinal']+1}
        receipt={'ordinal':nxt['ordinal'],'parent':state['tip'],'nonce':nonce,'state_digest':sha(nxt)}
        if item['receipt']!=receipt or item['digest']!=sha(receipt):
            raise ProofError('receipt or predecessor mismatch')
        state={**nxt,'tip':item['digest']}
        seen.add(nonce)
    if state!=bundle['accepted']: raise ProofError('accepted state mismatch')
    return {'verified':True,'records':len(bundle['receipts']),'tip':state['tip'],
            'identity':state['identity'],'scope':'self-contained integrity only'}

class Qualification(unittest.TestCase):
    def setUp(self):
        self.events=[dict(delta=2,gain=20,cost=10,loss=1,nonce='n1'),
                     dict(delta=1,gain=5,cost=3,loss=0,nonce='n2')]
        self.bundle=create_bundle(self.events)
    def changed(self,fn):
        b=copy.deepcopy(self.bundle); fn(b)
        with self.assertRaises(ProofError): verify_bundle(b)
    def test_valid_bundle(self):
        self.assertEqual(verify_bundle(self.bundle)['records'],2)
    def test_cross_process_serialization(self):
        b=json.loads(encode(self.bundle))
        self.assertEqual(verify_bundle(b),verify_bundle(self.bundle))
    def test_deterministic_manifest(self):
        self.assertEqual(self.bundle,create_bundle(self.events))
    def test_changed_event(self):
        self.changed(lambda b:b['receipts'][0]['event'].__setitem__('delta',999))
    def test_truncated_history(self):
        self.changed(lambda b:b['receipts'].pop())
    def test_reordered_history(self):
        self.changed(lambda b:b['receipts'].reverse())
    def test_changed_accepted_state(self):
        self.changed(lambda b:b['accepted'].__setitem__('state',99))
    def test_duplicate_nonce(self):
        with self.assertRaisesRegex(ProofError,'replayed nonce'):
            create_bundle(self.events+[self.events[0]])
    def test_negative_resources(self):
        with self.assertRaisesRegex(ProofError,'negative resource'):
            create_bundle([dict(delta=1,gain=0,cost=200,loss=0,nonce='bad')])
    def test_nonfinite_and_boolean_inputs(self):
        for invalid in (float('nan'),True,1.5):
            with self.assertRaises(ProofError):
                create_bundle([dict(delta=invalid,gain=1,cost=0,loss=0,nonce='bad')])
    def test_rehashed_tampering_still_detected_by_chain(self):
        b=copy.deepcopy(self.bundle)
        b['receipts'][0]['event']['delta']=999
        b['manifest_digest']=sha({k:b[k] for k in ('format','genesis','accepted','receipts')})
        with self.assertRaisesRegex(ProofError,'receipt'): verify_bundle(b)
    def test_empty_archive(self):
        self.assertEqual(verify_bundle(create_bundle([]))['records'],0)

if __name__=='__main__':
    unittest.main()
