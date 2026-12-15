"""SELF-BOUND-091: signed witness succession and historical refusal.

Synthetic Ed25519 signing identities; no off-host custody or quantum hardware.
This state machine does not establish external finality.
"""
import hashlib
import json
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

PROTOCOL="SELF-BOUND-091/WITNESS-SUCCESSION-1"
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(x):
    return hashlib.sha256(x).hexdigest()
def pubbytes(pub):
    return pub.public_bytes(encoding=serialization.Encoding.Raw,
                            format=serialization.PublicFormat.Raw)
def fingerprint(pub):
    return sha(pubbytes(pub))
def sign(key,role,body):
    packet={"protocol":PROTOCOL,"role":role,"body":body}
    return {"packet":packet,"signature":key.sign(canonical(packet)).hex()}
def verify(signed,role,pub):
    packet=signed["packet"]
    if packet.get("protocol")!=PROTOCOL or packet.get("role")!=role:
        raise ValueError("wrong signing domain")
    try:pub.verify(bytes.fromhex(signed["signature"]),canonical(packet))
    except (InvalidSignature,ValueError) as exc:raise ValueError("bad signature") from exc
    return packet["body"]
def transition(old_key,new_key,domain,source,epoch,old_tip,sequence):
    body={"domain":domain,"source":sha(source),"epoch":epoch,
          "old":fingerprint(old_key.public_key()),
          "new":fingerprint(new_key.public_key()),
          "predecessor":old_tip,"sequence":sequence}
    return {"old_signature":sign(old_key,"ROTATE_FROM",body),
            "new_signature":sign(new_key,"ROTATE_TO",body)}
def observation(key,domain,source,epoch,sequence,tip,signs):
    if not isinstance(signs,(list,tuple)) or len(signs)!=8 or any(type(x)is not int or x not in (-1,1) for x in signs):
        raise ValueError("invalid eight-sign syndrome")
    body={"domain":domain,"source":sha(source),"epoch":epoch,
          "sequence":sequence,"tip":tip,"syndrome":list(signs)}
    return sign(key,"OBSERVE",body)
class Ledger:
    def __init__(self,source,keys):
        if not source or len(keys)<3:
            raise ValueError("three named initial witnesses required")
        marks=[fingerprint(p) for p in keys.values()]
        if len(set(marks))!=len(marks):raise ValueError("shared signing keys")
        self.source=source
        self.active={d:{"key":p,"epoch":0,"sequence":0} for d,p in keys.items()}
        self.retired=set()
        self.records=[];self.tip="0"*64
        self.pending={}
        self.authorized_custody_highwater=0
    def append(self,kind,payload):
        r={"protocol":PROTOCOL,"index":len(self.records),"previous":self.tip,
           "kind":kind,"payload":payload}
        self.tip=sha(canonical(r))
        self.records.append(r)
    def pin(self):return len(self.records),self.tip
    def verify_history(self,pin=None):
        prev="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["index"]!=i or r["previous"]!=prev:
                raise ValueError("corrupt predecessor")
            prev=sha(canonical(r))
        if prev!=self.tip:raise ValueError("corrupt tip")
        return "HOLD_PIN_MISMATCH" if pin is not None and self.pin()!=pin else "MATCH_LOCAL_CHAIN"
    def propose(self,receipt,new_pub):
        old=receipt["old_signature"]["packet"]["body"]
        domain=old["domain"]
        if domain not in self.active:raise ValueError("untrusted domain")
        entry=self.active[domain]
        oldbody=verify(receipt["old_signature"],"ROTATE_FROM",entry["key"])
        newbody=verify(receipt["new_signature"],"ROTATE_TO",new_pub)
        if oldbody!=newbody:raise ValueError("inconsistent rotation")
        if oldbody["source"]!=sha(self.source):raise ValueError("wrong original")
        if oldbody["old"]!=fingerprint(entry["key"]) or oldbody["new"]!=fingerprint(new_pub):
            raise ValueError("wrong key commitment")
        if type(oldbody["epoch"])is not int or oldbody["epoch"]!=entry["epoch"]+1:
            return "HOLD_EPOCH"
        if type(oldbody["sequence"])is not int or oldbody["sequence"]!=entry["sequence"]:
            return "HOLD_STALE_SEQUENCE"
        if oldbody["predecessor"]!=self.tip:
            return "HOLD_STALE_PREDECESSOR"
        proposed=fingerprint(new_pub)
        all_active={fingerprint(a["key"]) for a in self.active.values()}
        if proposed in all_active or proposed in self.retired:
            return "HOLD_REUSED_KEY"
        pid=sha(canonical(receipt))
        if pid in self.pending:return "HOLD_REPLAY"
        self.pending[pid]=(domain,receipt,new_pub,self.tip)
        self.append("ROTATION_PROPOSAL",{"id":pid,"body":oldbody,
                   "old_signature":receipt["old_signature"]["signature"],
                   "new_signature":receipt["new_signature"]["signature"]})
        return pid
    def admit(self,pid):
        if pid not in self.pending:return "HOLD_UNKNOWN_PROPOSAL"
        domain,receipt,new_pub,parent_tip=self.pending[pid]
        # The proposal has been appended once; require that this is still
        # the latest event, and no other proposal can compete for this parent.
        matching=[k for k,v in self.pending.items()
                  if v[0]==domain and v[3]==parent_tip]
        if len(matching)!=1:return "HOLD_COMPETING_ROTATIONS"
        last=self.records[-1]
        if last["kind"]!="ROTATION_PROPOSAL" or last["payload"]["id"]!=pid:
            return "HOLD_STALE_PREDECESSOR"
        entry=self.active[domain]
        body=receipt["old_signature"]["packet"]["body"]
        if body["epoch"]!=entry["epoch"]+1 or body["sequence"]!=entry["sequence"]:
            return "HOLD_EPOCH"
        self.retired.add(fingerprint(entry["key"]))
        self.active[domain]={"key":new_pub,"epoch":body["epoch"],"sequence":entry["sequence"]}
        del self.pending[pid]
        self.append("ROTATION_ADMISSION",{"domain":domain,"epoch":body["epoch"],
                                          "retired":body["old"],"active":body["new"],"proposal":pid})
        return "ADMITTED"
    def observe(self,r):
        body=r["packet"]["body"]
        domain=body["domain"]
        if domain not in self.active:raise ValueError("unknown domain")
        entry=self.active[domain]
        verify(r,"OBSERVE",entry["key"])
        if body["source"]!=sha(self.source):raise ValueError("wrong source")
        if body["epoch"]!=entry["epoch"]:return "HOLD_RETIRED_OR_STALE"
        if body["sequence"]!=entry["sequence"]:return "HOLD_REPLAY"
        if body["tip"]!=self.tip:return "HOLD_STALE_PREDECESSOR"
        signs=body["syndrome"]
        if not isinstance(signs,list) or len(signs)!=8 or any(type(x)is not int or x not in (-1,1) for x in signs):
            raise ValueError("invalid syndrome")
        entry["sequence"]+=1
        self.append("SIGNED_OBSERVATION",{"domain":domain,"epoch":entry["epoch"],
                    "sequence":body["sequence"],"syndrome":signs,"signature":r["signature"]})
        return "AUTHENTICATED_OBSERVATION"

class Qualification(unittest.TestCase):
    def setUp(self):
        self.source=b"frozen-source"
        self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
        self.ledger=Ledger(self.source,dict(zip("ABC",[k.public_key() for k in self.keys])))
        self.next=Ed25519PrivateKey.generate()
    def rotation(self,epoch=1,sequence=0,tip=None,new=None,old=None):
        return transition(old or self.keys[0],new or self.next,"A",self.source,epoch,
                          self.ledger.tip if tip is None else tip,sequence)
    def test_01_registry_initial(self):self.assertEqual(len(self.ledger.active),3)
    def test_02_distinct_fingerprints(self):self.assertEqual(len({fingerprint(x.public_key()) for x in self.keys}),3)
    def test_03_initial_epoch(self):self.assertEqual(self.ledger.active["A"]["epoch"],0)
    def test_04_valid_proposal(self):
        self.assertEqual(len(self.ledger.propose(self.rotation(),self.next.public_key())),64)
    def test_05_proposal_does_not_rotate(self):
        self.ledger.propose(self.rotation(),self.next.public_key())
        self.assertEqual(self.ledger.active["A"]["epoch"],0)
    def test_06_admission(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key())
        self.assertEqual(self.ledger.admit(pid),"ADMITTED")
        self.assertEqual(self.ledger.active["A"]["epoch"],1)
    def test_07_old_key_retired(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        self.assertIn(fingerprint(self.keys[0].public_key()),self.ledger.retired)
    def test_08_retired_signature_rejected(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        r=observation(self.keys[0],"A",self.source,0,0,self.ledger.tip,[1]*8)
        with self.assertRaises(ValueError):self.ledger.observe(r)
    def test_09_new_signature_accepted(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        r=observation(self.next,"A",self.source,1,0,self.ledger.tip,[1]*8)
        self.assertEqual(self.ledger.observe(r),"AUTHENTICATED_OBSERVATION")
    def test_10_replay_observation(self):
        r=observation(self.keys[0],"A",self.source,0,0,self.ledger.tip,[1]*8)
        self.ledger.observe(r)
        self.assertEqual(self.ledger.observe(r),"HOLD_REPLAY")
    def test_11_wrong_source(self):
        r=observation(self.keys[0],"A",b"other",0,0,self.ledger.tip,[1]*8)
        with self.assertRaises(ValueError):self.ledger.observe(r)
    def test_12_forged_old_rotation(self):
        r=self.rotation();r["old_signature"]["packet"]["body"]["epoch"]=5
        with self.assertRaises(ValueError):self.ledger.propose(r,self.next.public_key())
    def test_13_forged_new_rotation(self):
        r=self.rotation();r["new_signature"]["signature"]="00"*64
        with self.assertRaises(ValueError):self.ledger.propose(r,self.next.public_key())
    def test_14_epoch_skip_hold(self):
        self.assertEqual(self.ledger.propose(self.rotation(epoch=2),self.next.public_key()),"HOLD_EPOCH")
    def test_15_stale_sequence_hold(self):
        self.assertEqual(self.ledger.propose(self.rotation(sequence=2),self.next.public_key()),"HOLD_STALE_SEQUENCE")
    def test_16_stale_predecessor_hold(self):
        self.assertEqual(self.ledger.propose(self.rotation(tip="f"*64),self.next.public_key()),"HOLD_STALE_PREDECESSOR")
    def test_17_unknown_admission(self):self.assertEqual(self.ledger.admit("f"*64),"HOLD_UNKNOWN_PROPOSAL")
    def test_18_rotation_replay(self):
        r=self.rotation();self.ledger.propose(r,self.next.public_key())
        self.assertEqual(self.ledger.propose(r,self.next.public_key()),"HOLD_STALE_PREDECESSOR")
    def test_19_cross_domain_key_reuse(self):
        r=transition(self.keys[0],self.keys[1],"A",self.source,1,self.ledger.tip,0)
        self.assertEqual(self.ledger.propose(r,self.keys[1].public_key()),"HOLD_REUSED_KEY")
    def test_20_second_succession(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        third=Ed25519PrivateKey.generate()
        r=transition(self.next,third,"A",self.source,2,self.ledger.tip,0)
        pid2=self.ledger.propose(r,third.public_key())
        self.assertEqual(self.ledger.admit(pid2),"ADMITTED")
        self.assertEqual(self.ledger.active["A"]["epoch"],2)
    def test_21_retired_key_cannot_return(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        r=transition(self.next,self.keys[0],"A",self.source,2,self.ledger.tip,0)
        self.assertEqual(self.ledger.propose(r,self.keys[0].public_key()),"HOLD_REUSED_KEY")
    def test_22_other_domain_unaffected(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        self.assertEqual(self.ledger.active["B"]["epoch"],0)
    def test_23_other_domain_observation(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        r=observation(self.keys[1],"B",self.source,0,0,self.ledger.tip,[1]*8)
        self.assertEqual(self.ledger.observe(r),"AUTHENTICATED_OBSERVATION")
    def test_24_observation_signature_mutation(self):
        r=observation(self.keys[0],"A",self.source,0,0,self.ledger.tip,[1]*8)
        r["packet"]["body"]["syndrome"]=[-1]*8
        with self.assertRaises(ValueError):self.ledger.observe(r)
    def test_25_bad_syndrome(self):
        with self.assertRaises(ValueError):observation(self.keys[0],"A",self.source,0,0,self.ledger.tip,[0]*8)
    def test_26_bad_registry(self):
        with self.assertRaises(ValueError):Ledger(self.source,{"A":self.keys[0].public_key()})
    def test_27_shared_registry_key(self):
        with self.assertRaises(ValueError):Ledger(self.source,{"A":self.keys[0].public_key(),"B":self.keys[0].public_key(),"C":self.keys[2].public_key()})
    def test_28_hash_chain(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        self.assertEqual(self.ledger.verify_history(),"MATCH_LOCAL_CHAIN")
    def test_29_tamper_detected(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        self.ledger.records[0]["payload"]["id"]="altered"
        with self.assertRaises(ValueError):self.ledger.verify_history()
    def test_30_stale_external_pin(self):
        pin=self.ledger.pin();self.ledger.propose(self.rotation(),self.next.public_key())
        self.assertEqual(self.ledger.verify_history(pin),"HOLD_PIN_MISMATCH")
    def test_31_no_custody_promotion(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        self.assertEqual(self.ledger.authorized_custody_highwater,0)
    def test_32_successor_observation_sequence(self):
        pid=self.ledger.propose(self.rotation(),self.next.public_key());self.ledger.admit(pid)
        r=observation(self.next,"A",self.source,1,0,self.ledger.tip,[1]*8)
        self.ledger.observe(r)
        self.assertEqual(self.ledger.active["A"]["sequence"],1)

if __name__=="__main__":unittest.main()
