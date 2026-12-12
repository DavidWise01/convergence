import hashlib,json,tempfile,unittest
from pathlib import Path
from brace_evidence_intake_v58 import inspect,canon,FIELDS,ROLES
A="a"*64;B="b"*64;C="c"*64
def sha(b):return hashlib.sha256(b).hexdigest()
class IntakeV58(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory()
  self.root=Path(self.temp.name)
  self.m={"domain":"BRACE/RECOVERY-EVIDENCE/v58","registryTip":A,
          "consumptionTip":B,"challenge":"independently-issued-v58-challenge-0001",
          "epoch":7,"custodians":{}}
  self.p={"domain":"BRACE/INDEPENDENT-PINS/v58","registryTip":A,
          "consumptionTip":B,"challenge":self.m["challenge"],"epoch":7,"sha256":{}}
  for i,role in enumerate(ROLES):
   org="organization-alpha" if i==0 else "organization-beta"
   c={"organization":org,"signerFingerprint":A if i==0 else B,"files":{}}
   pins={}
   for kind in FIELDS:
    data=(role+":"+kind).encode()
    path=self.root/(role+"-"+kind+".bin")
    path.write_bytes(data);c["files"][kind]=str(path);pins[kind]=sha(data)
   self.m["custodians"][role]=c;self.p["sha256"][role]=pins
 def tearDown(self):self.temp.cleanup()
 def screen(self):return inspect(canon(self.m),canon(self.p))
 def denied(self):
  with self.assertRaises(ValueError):self.screen()
 def test_01_screen_nonfinal(self):
  r=self.screen();self.assertEqual(r["filesVerified"],14)
  self.assertFalse(r["powerCycleObserved"]);self.assertEqual(r["externalFinality"],"HOLD")
 def test_02_wrong_highwater(self):self.p["registryTip"]=C;self.denied()
 def test_03_wrong_consumption_pin(self):self.p["consumptionTip"]=C;self.denied()
 def test_04_challenge_substitution(self):self.p["challenge"]="unmatched-challenge-v58-0002";self.denied()
 def test_05_epoch_substitution(self):self.p["epoch"]=8;self.denied()
 def test_06_missing_original(self):
  Path(self.m["custodians"]["custodian-a"]["files"]["identity"]).unlink();self.denied()
 def test_07_changed_original(self):
  Path(self.m["custodians"]["custodian-b"]["files"]["retention"]).write_bytes(b"modified");self.denied()
 def test_08_unpinned_digest(self):
  self.p["sha256"]["custodian-a"]["authority"]=C;self.denied()
 def test_09_shared_organization(self):
  self.m["custodians"]["custodian-b"]["organization"]="organization-alpha";self.denied()
 def test_10_shared_root(self):
  self.m["custodians"]["custodian-b"]["signerFingerprint"]=A;self.denied()
 def test_11_reused_file(self):
  self.m["custodians"]["custodian-b"]["files"]["identity"]=self.m["custodians"]["custodian-a"]["files"]["identity"];self.denied()
 def test_12_extra_field(self):
  self.m["custodians"]["custodian-a"]["approved"]=True;self.denied()
 def test_13_noncanonical_manifest(self):
  with self.assertRaises(ValueError):inspect(json.dumps(self.m),canon(self.p))
 def test_14_empty_original(self):
  Path(self.m["custodians"]["custodian-a"]["files"]["witness"]).write_bytes(b"");self.denied()
 def test_15_wrong_domain(self):
  self.m["domain"]="BRACE/RECOVERY-EVIDENCE/v57";self.denied()
if __name__=="__main__":unittest.main()
