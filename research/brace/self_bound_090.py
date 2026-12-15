"""SELF-BOUND-090 — authenticated syndrome witnesses, bounded synthetic qualification.

Three independently NAMED Ed25519 identities are not evidence of independently
controlled custodians. No quantum hardware or external finality is established.
"""
import hashlib
import json
import math
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from research.brace.self_bound_089 import vote
from research.brace.self_bound_086 import logical, pauli, syndrome, CORRECTION, fidelity

PROTOCOL="SELF-BOUND-090/WITNESS-1"

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def fingerprint(public):
    raw=public.public_bytes(encoding=serialization.Encoding.Raw,
                            format=serialization.PublicFormat.Raw)
    return sha(raw)
def signatures_equal(a,b):
    return fingerprint(a)==fingerprint(b)
def evidence(key,domain,source,session,sequence,group,rows,previous="0"*64):
    body={"protocol":PROTOCOL,"domain":domain,"source":sha(source),"session":session,
          "sequence":sequence,"group":group,"previous":previous,"rows":rows}
    return {"body":body,"signature":key.sign(canonical(body)).hex()}
def validate_rows(rows):
    if not isinstance(rows,list) or len(rows)<3 or len(rows)%2==0:
        raise ValueError("odd number of readings required")
    for row in rows:
        if not isinstance(row,list) or len(row)!=8 or any(type(x) is not int or x not in (-1,1) for x in row):
            raise ValueError("invalid syndrome reading")
    return rows

class Registry:
    def __init__(self,entries):
        if len(entries)<3 or not all(isinstance(d,str) and d and d.isascii() for d in entries):
            raise ValueError("three named domains required")
        self.keys=dict(entries)
        marks=[fingerprint(k) for k in self.keys.values()]
        if len(set(marks))!=len(marks):
            raise ValueError("distinct domains may not share a public key")
    def verify(self,receipt,source,session):
        body=receipt["body"]
        if body.get("protocol")!=PROTOCOL or body.get("domain") not in self.keys:
            raise ValueError("unknown signing domain")
        if body.get("source")!=sha(source) or body.get("session")!=session:
            raise ValueError("wrong source or session")
        if type(body.get("sequence")) is not int or body["sequence"]<0 or type(body.get("group")) is not int or body["group"]<0:
            raise ValueError("invalid sequence or group")
        if not isinstance(body.get("previous"),str) or len(body["previous"])!=64:
            raise ValueError("invalid predecessor")
        validate_rows(body.get("rows"))
        try:self.keys[body["domain"]].verify(bytes.fromhex(receipt["signature"]),canonical(body))
        except (InvalidSignature,ValueError) as ex:raise ValueError("invalid signature") from ex
        return body

def signed_vote(rows,margin):
    """Majority/margin only; supported-syndrome validation occurs AFTER consensus."""
    validate_rows(rows)
    if type(margin) is not int or margin<1 or margin%2==0 or margin>len(rows):
        raise ValueError("invalid majority margin")
    tallies=[sum(r[i] for r in rows) for i in range(8)]
    signs=tuple(1 if v>0 else -1 for v in tallies)
    return ("VOTE_ACCEPTED" if min(abs(v) for v in tallies)>=margin
            else "HOLD_AMBIGUOUS",signs,tallies)

def batch_consensus(receipts,registry,source,session,expected_seq=0,expected_previous="0"*64,margin=3):
    if len(receipts)<3 or len(receipts)%2==0:
        return "HOLD_MISSING_WITNESSES",None,[]
    bodies=[registry.verify(r,source,session) for r in receipts]
    domains=[b["domain"] for b in bodies]
    groups=[b["group"] for b in bodies]
    if len(set(domains))!=len(domains) or len(set(groups))!=len(groups):
        return "HOLD_SHARED_PROVENANCE",None,bodies
    if any(b["sequence"]!=expected_seq or b["previous"]!=expected_previous for b in bodies):
        return "HOLD_REPLAY_OR_STALE",None,bodies
    per=[]
    for b in bodies:
        decision,signs,_=signed_vote(b["rows"],margin)
        if decision!="VOTE_ACCEPTED":return "HOLD_AMBIGUOUS",None,bodies
        per.append(signs)
    decision,signs,_=signed_vote([list(x) for x in per],margin)
    if decision!="VOTE_ACCEPTED":return "HOLD_CONFLICT",None,bodies
    if signs not in CORRECTION:return "HOLD_UNKNOWN_SYNDROME",None,bodies
    return "AUTHENTICATED_CONSENSUS",signs,bodies

class ObservationLedger:
    def __init__(self,source,session,registry):
        if not source or not isinstance(session,str) or not session:
            raise ValueError("original and session required")
        self.source=source;self.session=session;self.registry=registry
        self.records=[];self.tip="0"*64;self.sequence=0
        self.authorized_highwater=0
        self.consumed=set()
    def append(self,kind,payload):
        record={"protocol":PROTOCOL,"index":len(self.records),
                "previous":self.tip,"kind":kind,"payload":payload}
        self.tip=sha(canonical(record));self.records.append(record)
    def pin(self):return len(self.records),self.tip
    def verify(self,pin=None):
        prev="0"*64
        for i,r in enumerate(self.records):
            if r["protocol"]!=PROTOCOL or r["index"]!=i or r["previous"]!=prev:
                raise ValueError("broken temporal chain")
            prev=sha(canonical(r))
        if prev!=self.tip:raise ValueError("tip mismatch")
        return "HOLD_PIN_MISMATCH" if pin is not None and pin!=self.pin() else "MATCH_LOCAL_CHAIN"
    def admit(self,receipts,margin=3):
        # Authentication before admission; replays never count as new witnesses.
        result,signs,bodies=batch_consensus(receipts,self.registry,self.source,
                        self.session,self.sequence,margin=margin)
        digests=[sha(canonical(r)) for r in receipts]
        if any(d in self.consumed for d in digests):
            result="HOLD_REPLAY_OR_STALE";signs=None
        # Retain authenticated evidence even when not admitted.
        self.append("OBSERVATION",{"decision":result,"receipt_digests":digests,
            "signed_receipts":receipts})
        if result!="AUTHENTICATED_CONSENSUS":
            self.append("HOLD",{"reason":result})
            return result,signs
        self.consumed.update(digests)
        self.sequence+=1
        self.append("ADMITTED_OBSERVATION",{"syndrome":list(signs),"sequence":self.sequence})
        return result,signs

def make_fixture(s=None,seq=0,session="session-A",source=b"frozen-original",
                 previous="0"*64,domains=("A","B","C")):
    keys=[Ed25519PrivateKey.generate() for _ in domains]
    registry=Registry(dict(zip(domains,(x.public_key() for x in keys))))
    signs=s or (1,)*8
    receipts=[evidence(k,d,source,session,seq,i,[list(signs)]*5,previous)
              for i,(k,d) in enumerate(zip(keys,domains))]
    return keys,registry,receipts

class Qualification(unittest.TestCase):
    def setUp(self):
        self.source=b"frozen-original";self.session="session-A"
        self.keys,self.registry,self.receipts=make_fixture()
    def test_01_valid_consensus(self):
        self.assertEqual(batch_consensus(self.receipts,self.registry,self.source,self.session)[0],"AUTHENTICATED_CONSENSUS")
    def test_02_three_distinct_keys(self):
        self.assertEqual(len(set(fingerprint(k.public_key()) for k in self.keys)),3)
    def test_03_shared_key_refused_in_registry(self):
        with self.assertRaises(ValueError):Registry({"A":self.keys[0].public_key(),"B":self.keys[0].public_key(),"C":self.keys[2].public_key()})
    def test_04_missing_witnesses(self):
        self.assertEqual(batch_consensus(self.receipts[:2],self.registry,self.source,self.session)[0],"HOLD_MISSING_WITNESSES")
    def test_05_same_domain_refused(self):
        r=[self.receipts[0],self.receipts[0],self.receipts[2]]
        self.assertEqual(batch_consensus(r,self.registry,self.source,self.session)[0],"HOLD_SHARED_PROVENANCE")
    def test_06_same_group_refused(self):
        r=list(self.receipts)
        r[1]=evidence(self.keys[1],"B",self.source,self.session,0,0,[[1]*8]*5)
        self.assertEqual(batch_consensus(r,self.registry,self.source,self.session)[0],"HOLD_SHARED_PROVENANCE")
    def test_07_forged_sign_rejected(self):
        r=json.loads(json.dumps(self.receipts))
        r[0]["body"]["group"]=99
        with self.assertRaises(ValueError):batch_consensus(r,self.registry,self.source,self.session)
    def test_08_wrong_source(self):
        with self.assertRaises(ValueError):batch_consensus(self.receipts,self.registry,b"changed",self.session)
    def test_09_wrong_session(self):
        with self.assertRaises(ValueError):batch_consensus(self.receipts,self.registry,self.source,"wrong")
    def test_10_unknown_domain(self):
        r=list(self.receipts)
        r[0]=evidence(self.keys[0],"D",self.source,self.session,0,0,[[1]*8]*5)
        with self.assertRaises(ValueError):batch_consensus(r,self.registry,self.source,self.session)
    def test_11_wrong_signing_key(self):
        r=list(self.receipts)
        r[1]=evidence(self.keys[0],"B",self.source,self.session,0,1,[[1]*8]*5)
        with self.assertRaises(ValueError):batch_consensus(r,self.registry,self.source,self.session)
    def test_12_stale_sequence(self):
        self.assertEqual(batch_consensus(self.receipts,self.registry,self.source,self.session,expected_seq=1)[0],"HOLD_REPLAY_OR_STALE")
    def test_13_stale_predecessor(self):
        self.assertEqual(batch_consensus(self.receipts,self.registry,self.source,self.session,expected_previous="a"*64)[0],"HOLD_REPLAY_OR_STALE")
    def test_14_wrong_rows(self):
        r=list(self.receipts);r[0]=evidence(self.keys[0],"A",self.source,self.session,0,0,[[0]*8]*5)
        with self.assertRaises(ValueError):batch_consensus(r,self.registry,self.source,self.session)
    def test_15_unanimous_wrong_can_pass_authentication(self):
        # Signing attests the message's key origin, not physical truth.
        rows=[[-1]*8]*5
        r=[evidence(k,d,self.source,self.session,0,i,rows)
           for i,(k,d) in enumerate(zip(self.keys,"ABC"))]
        decision,_,_=batch_consensus(r,self.registry,self.source,self.session)
        self.assertEqual(decision,"HOLD_UNKNOWN_SYNDROME")
    def test_16_conflicting_signed_observations(self):
        r=list(self.receipts)
        r[1]=evidence(self.keys[1],"B",self.source,self.session,0,1,[[-1]*8]*5)
        self.assertEqual(batch_consensus(r,self.registry,self.source,self.session)[0],"HOLD_CONFLICT")
    def test_17_ambiguous_reading(self):
        r=list(self.receipts)
        r[1]=evidence(self.keys[1],"B",self.source,self.session,0,1,[[1]*8]*4+[[-1]*8])
        self.assertEqual(batch_consensus(r,self.registry,self.source,self.session,margin=5)[0],"HOLD_AMBIGUOUS")
    def test_18_ledger_admission(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        self.assertEqual(l.admit(self.receipts)[0],"AUTHENTICATED_CONSENSUS")
        self.assertEqual(l.sequence,1)
    def test_19_admission_does_not_grant_custody(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        l.admit(self.receipts)
        self.assertEqual(l.authorized_highwater,0)
    def test_20_replay_refused(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        l.admit(self.receipts)
        self.assertEqual(l.admit(self.receipts)[0],"HOLD_REPLAY_OR_STALE")
    def test_21_fresh_sequence_admitted(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        l.admit(self.receipts)
        more=[evidence(k,d,self.source,self.session,1,i,[[1]*8]*5)
              for i,(k,d) in enumerate(zip(self.keys,"ABC"))]
        self.assertEqual(l.admit(more)[0],"AUTHENTICATED_CONSENSUS")
        self.assertEqual(l.sequence,2)
    def test_22_signed_conflict_retained(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        r=list(self.receipts)
        r[1]=evidence(self.keys[1],"B",self.source,self.session,0,1,[[-1]*8]*5)
        self.assertEqual(l.admit(r)[0],"HOLD_CONFLICT")
        self.assertEqual(l.records[-1]["kind"],"HOLD")
    def test_23_conflict_does_not_advance_sequence(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        r=list(self.receipts)
        r[1]=evidence(self.keys[1],"B",self.source,self.session,0,1,[[-1]*8]*5)
        l.admit(r)
        self.assertEqual(l.sequence,0)
    def test_24_ledger_tamper(self):
        l=ObservationLedger(self.source,self.session,self.registry);l.admit(self.receipts)
        l.records[0]["payload"]["decision"]="FAKE"
        with self.assertRaises(ValueError):l.verify()
    def test_25_pin_mismatch(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        pin=l.pin();l.admit(self.receipts)
        self.assertEqual(l.verify(pin),"HOLD_PIN_MISMATCH")
    def test_26_ledger_integrity(self):
        l=ObservationLedger(self.source,self.session,self.registry)
        l.admit(self.receipts)
        self.assertEqual(l.verify(),"MATCH_LOCAL_CHAIN")
    def test_27_real_single_pauli_syndrome(self):
        state=pauli(logical(1,1j),"Y",4)
        signs=syndrome(state)
        self.assertIn(signs,CORRECTION)
    def test_28_signed_real_syndrome(self):
        signs=syndrome(pauli(logical(1,1j),"Z",7))
        rec=[evidence(k,d,self.source,self.session,0,i,[list(signs)]*5)
             for i,(k,d) in enumerate(zip(self.keys,"ABC"))]
        self.assertEqual(batch_consensus(rec,self.registry,self.source,self.session)[0],"AUTHENTICATED_CONSENSUS")
    def test_29_wrong_sign_is_not_authenticated_truth(self):
        original=logical(1,1j)
        state=pauli(original,"X",0)
        fake=[evidence(k,d,self.source,self.session,0,i,[[1]*8]*5)
              for i,(k,d) in enumerate(zip(self.keys,"ABC"))]
        _,chosen,_=batch_consensus(fake,self.registry,self.source,self.session)
        self.assertEqual(chosen,(1,)*8)
        self.assertLess(fidelity(original,state),1)
    def test_30_bad_public_key_count(self):
        with self.assertRaises(ValueError):Registry({"A":self.keys[0].public_key()})
    def test_31_invalid_sequence(self):
        r=list(self.receipts)
        r[0]=evidence(self.keys[0],"A",self.source,self.session,True,0,[[1]*8]*5)
        with self.assertRaises(ValueError):batch_consensus(r,self.registry,self.source,self.session)
    def test_32_receipt_digest_differs_on_signed_change(self):
        a=self.receipts[0]
        b=evidence(self.keys[0],"A",self.source,self.session,1,0,[[1]*8]*5)
        self.assertNotEqual(sha(canonical(a)),sha(canonical(b)))

if __name__=="__main__":unittest.main()
