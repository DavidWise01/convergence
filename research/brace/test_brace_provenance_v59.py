import hashlib,tempfile,unittest
from pathlib import Path
from brace_evidence_intake_v58 import canon,ROLES,FIELDS
from brace_provenance_v59 import reconcile
A="a"*64;B="b"*64
def digest(s):return hashlib.sha256(s).hexdigest()
class Provenance(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.root=Path(self.tmp.name)
  self.m={"domain":"BRACE/RECOVERY-EVIDENCE/v58","registryTip":A,
    "consumptionTip":B,"challenge":"external-caller-challenge-v59-0001",
    "epoch":8,"custodians":{}}
  self.p={"domain":"BRACE/INDEPENDENT-PINS/v58","registryTip":A,
    "consumptionTip":B,"challenge":self.m["challenge"],"epoch":8,"sha256":{}}
  for role,org,fp in (("custodian-a","organization-alpha",A),
                       ("custodian-b","organization-beta",B)):
   fs={};ps={}
   for kind in FIELDS:
    data=(role+":"+kind).encode()
    f=self.root/(role+kind+".bin");f.write_bytes(data)
    fs[kind]=str(f);ps[kind]=hashlib.sha256(data).hexdigest()
   self.m["custodians"][role]={"organization":org,"signerFingerprint":fp,"files":fs}
   self.p["sha256"][role]=ps
  self.a=canon(self.p);self.b=self.a
  self.anchor={"domain":"BRACE/INDEPENDENT-PROVENANCE/v59",
    "sha256":{"source-a":digest(self.a.encode()),"source-b":digest(self.b.encode())},
    "registryTip":A,"consumptionTip":B,"challenge":self.m["challenge"],"epoch":8,
    "sourceOperators":{"source-a":"provenance-alpha","source-b":"provenance-beta"}}
 def tearDown(self):self.tmp.cleanup()
 def runit(self):return reconcile(canon(self.m),self.a,self.b,canon(self.anchor))
 def denied(self):
  with self.assertRaises(ValueError):self.runit()
 def test_01_valid_bytes_still_hold(self):
  r=self.runit();self.assertEqual(r["localOriginalsRead"],14)
  self.assertFalse(r["pinOperatorIndependenceProven"])
  self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_changed_second_ledger(self):
  self.b=canon({**self.p,"epoch":9});self.anchor["sha256"]["source-b"]=digest(self.b.encode());self.denied()
 def test_03_stale_first_digest(self):
  self.anchor["sha256"]["source-a"]=B;self.denied()
 def test_04_stale_second_digest(self):
  self.anchor["sha256"]["source-b"]=A;self.denied()
 def test_05_wrong_registry_pin(self):
  self.anchor["registryTip"]=B;self.denied()
 def test_06_wrong_consumption_pin(self):
  self.anchor["consumptionTip"]=A;self.denied()
 def test_07_wrong_nonce(self):
  self.anchor["challenge"]="different-caller-challenge-v59-0002";self.denied()
 def test_08_wrong_epoch(self):
  self.anchor["epoch"]=9;self.denied()
 def test_09_same_operator(self):
  self.anchor["sourceOperators"]["source-b"]="provenance-alpha";self.denied()
 def test_10_changed_original(self):
  Path(self.m["custodians"]["custodian-a"]["files"]["retention"]).write_bytes(b"tampered");self.denied()
 def test_11_removed_original(self):
  Path(self.m["custodians"]["custodian-b"]["files"]["restore"]).unlink();self.denied()
 def test_12_wrong_domain(self):
  self.anchor["domain"]="BRACE/INDEPENDENT-PROVENANCE/v58";self.denied()
 def test_13_unexpected_anchor_field(self):
  self.anchor["approved"]=True;self.denied()
 def test_14_malformed_noncanonical_source(self):
  self.a=" "+self.a;self.denied()
 def test_15_identical_claimed_source_roots_are_not_independence(self):
  self.anchor["sourceOperators"]={"source-a":"one-control","source-b":"one-control"};self.denied()
if __name__=="__main__":unittest.main()
