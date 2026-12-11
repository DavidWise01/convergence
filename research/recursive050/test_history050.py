"""CONVERGENCE-050: full-chain fixture replay with authentic 047/048/049 tests.

Original source, enrollment, provenance, custodian receipt and remote bytes are
all regenerated from valid signatures. The keys remain LOCAL synthetic keys.
"""
import json,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import test_provenance048 as fixture048
from compare043 import canonical,hashbytes,digest
from custodian049 import ENROLL,GENESIS as GENESIS049,Intake,statement as custodian_statement,qualify as custodian_qualify
from history050 import CATALOG,Hold,audit_full

class CustodyHTTP(BaseHTTPRequestHandler):
    files={}
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/redirect":
            self.send_response(302);self.send_header("Location","/ack1a");self.end_headers();return
        body=type(self).files.get(self.path)
        if body is None:
            self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header("Content-Length",str(len(body)))
        self.end_headers();self.wfile.write(body)

class History050Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture048.Provenance048Tests.setUpClass()
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),CustodyHTTP)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base="http://127.0.0.1:"+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(timeout=5)
        fixture048.Provenance048Tests.tearDownClass()
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.fixture=fixture048.Provenance048Tests("test_001_original_three_anchor_provenance")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.key_sha=hashbytes(bytes.fromhex(self.pub))
        self.enrollment=self.root/"custodian-enrollment.json"
        self.enrollment.write_bytes(canonical({"schema":ENROLL,"custodian_id":"custodian_fixture_050",
            "authority_domain":"simulated_custodian_050","public_key_hex":self.pub}))
        self.enrollment_sha=hashbytes(self.enrollment.read_bytes())
        self.source=self.root/"original048.json"
        self.source.write_bytes(canonical(self.fixture.check()))
        self.source_sha=hashbytes(self.source.read_bytes())
        self.db=self.root/"custodian.sqlite";self.catalog=self.root/"catalog.json"
        self.entries=[];self.tip=GENESIS049
        self.add_record(1)
    def up_args(self):
        f=self.fixture;b=f.fixture
        return {"source_path":b.src_file,"source_sha":b.src_sha,
            "source_admin_pub":b.admin_src_pub,"source_admin_sha":b.admin_src_pin,
            "source_witness_pub":b.source_pub,
            "high_path":b.high_file,"high_sha":b.high_sha,
            "high_admin_pub":b.admin_high_pub,"high_admin_sha":b.admin_high_pin,
            "high_witness_pub":b.high_pub,
            "highwater_proof":b.proof,"highwater_predecessor":f.fixture.proof["predecessor"],
            "admission_path":f.admission_file,"admission_sha":f.admission_sha,
            "provenance_path":f.provenance_file,"provenance_sha":f.provenance_sha,
            "provenance_pub":f.ppub,"provenance_pub_sha":f.ppin,
            "expected_local_tip":f.previous,"nonce":f.nonce,
            "url_a":f.url+"/a","host_a":"127.0.0.1",
            "url_b":f.url+"/b","host_b":"127.0.0.1"}
    def add_record(self,ordinal):
        nonce="historical_050_nonce_"+str(ordinal).zfill(6)
        stmt=custodian_statement(ordinal,nonce,self.tip,self.source_sha,
            self.enrollment_sha,"custodian_fixture_050","simulated_custodian_050",self.key_sha)
        signature=self.key.sign(canonical(stmt)).hex()
        acknowledgment={"statement":stmt,"signature_hex":signature}
        acknowledgment["receipt_sha256"]=digest(acknowledgment)
        file=self.root/("ack-"+str(ordinal)+".json")
        raw=canonical(acknowledgment);file.write_bytes(raw)
        CustodyHTTP.files["/ack"+str(ordinal)+"a"]=raw
        CustodyHTTP.files["/ack"+str(ordinal)+"b"]=raw
        args={"source048_file":self.source,"source048_sha":self.source_sha,
            "enroll_file":self.enrollment,"enroll_sha":self.enrollment_sha,
            "custodian_id":"custodian_fixture_050","authority":"simulated_custodian_050",
            "public_pin":self.key_sha,"ack_file":file,"ack_sha":hashbytes(raw),
            "ordinal":ordinal,"nonce":nonce,"expected_previous":self.tip,
            "url_a":self.base+"/ack"+str(ordinal)+"a","host_a":"127.0.0.1",
            "url_b":self.base+"/ack"+str(ordinal)+"b","host_b":"127.0.0.1"}
        qualified=custodian_qualify(**args,loopback_test=True)
        with Intake(self.db,self.key_sha) as store:
            out=store.consume(qualified,self.tip)
        self.tip=out["tip"]
        self.entries.append({"ordinal":ordinal,
            "upstream048":{k:str(v) if isinstance(v,Path) else v
                           for k,v in self.up_args().items()},
            "custodian049":{k:str(v) if isinstance(v,Path) else v
                           for k,v in args.items()}})
        self.write_catalog()
    def write_catalog(self):
        self.catalog.write_bytes(canonical({"schema":CATALOG,"entries":self.entries}))
        self.catalog_sha=hashbytes(self.catalog.read_bytes())
    def audit(self,**kw):
        b=self.fixture.fixture
        args={"archive_path":self.db,"expected_tip":self.tip,
            "catalog_path":self.catalog,"catalog_sha":self.catalog_sha,
            "custodian_key_pin":self.key_sha,"source_admin_pin":b.admin_src_pin,
            "high_admin_pin":b.admin_high_pin,"provenance_key_pin":self.fixture.ppin,
            "loopback_test":True}
        args.update(kw)
        return audit_full(**args)
    def test_001_exact_historical_readback(self):
        r=self.audit()
        self.assertEqual(r["status"],"ALL_PINNED_ORIGINALS_REVERIFIED")
    def test_002_remains_non_promoting(self):
        r=self.audit()
        self.assertEqual((r["external_finality"],r["deployment"]),("HOLD","HOLD"))
    def test_003_reverifies_every_original(self):
        self.assertTrue(all(x["originals_verified"] for x in self.audit()["records"]))
    def test_004_correct_two_successors(self):
        self.add_record(2)
        self.assertEqual(self.audit()["count"],2)
    def test_005_missing_original048_denied(self):
        self.source.unlink()
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_006_mutated_original048_denied(self):
        self.source.write_bytes(self.source.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_007_missing_047_enrollment_denied(self):
        self.fixture.fixture.src_file.unlink()
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_008_changed_047_signature_denied(self):
        f=self.fixture.fixture
        f.src_file.write_bytes(f.src_file.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_009_missing_048_provenance_denied(self):
        self.fixture.provenance_file.unlink()
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_010_missing_049_acknowledgment_denied(self):
        Path(self.entries[0]["custodian049"]["ack_file"]).unlink()
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_011_forged_049_signature_denied(self):
        p=Path(self.entries[0]["custodian049"]["ack_file"])
        record=json.loads(p.read_bytes())
        record["signature_hex"]="0"*128
        p.write_bytes(canonical(record))
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_012_049_remote_publication_missing_denied(self):
        CustodyHTTP.files.pop("/ack1b",None)
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_013_competing_published_bytes_denied(self):
        CustodyHTTP.files["/ack1b"]=b"competing remote original"
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_014_changed_pinned_catalog_denied(self):
        self.catalog.write_bytes(self.catalog.read_bytes()+b" ")
        with self.assertRaisesRegex(Hold,"catalog missing or changed"):
            self.audit()
    def test_015_catalog_omits_history_denied(self):
        self.entries=[]
        self.write_catalog()
        with self.assertRaisesRegex(Hold,"schema or capacity"):
            self.audit()
    def test_016_swapped_history_ordinal_denied(self):
        self.entries[0]["ordinal"]=2;self.write_catalog()
        with self.assertRaisesRegex(Hold,"conflicting history index"):
            self.audit()
    def test_017_missing_second_original_denied(self):
        self.add_record(2);self.entries.pop();self.write_catalog()
        with self.assertRaisesRegex(Hold,"missing or unlisted"):
            self.audit()
    def test_018_retained_history_erasure_denied(self):
        with Intake(self.db,self.key_sha) as store:
            store.db.execute("DELETE FROM records")
        with self.assertRaisesRegex(Hold,"retained highwater chain invalid"):
            self.audit()
    def test_019_retained_commitment_mutation_denied(self):
        with Intake(self.db,self.key_sha) as store:
            store.db.execute("UPDATE records SET commitment=? WHERE ordinal=1",("f"*64,))
        with self.assertRaisesRegex(Hold,"retained highwater chain invalid"):
            self.audit()
    def test_020_false_trusted_highwater_denied(self):
        with self.assertRaisesRegex(Hold,"retained highwater chain invalid"):
            self.audit(expected_tip="f"*64)
    def test_021_substituted_admin_trust_pin_denied(self):
        with self.assertRaisesRegex(Hold,"trust anchor substituted"):
            self.audit(source_admin_pin="f"*64)
    def test_022_substituted_custodian_trust_pin_denied(self):
        with self.assertRaisesRegex(Hold,"retained highwater chain invalid"):
            self.audit(custodian_key_pin="f"*64)
    def test_023_changed_source_custodian_binding_denied(self):
        self.entries[0]["custodian049"]["source048_sha"]="f"*64
        self.write_catalog()
        with self.assertRaisesRegex(Hold,"original history qualification failed"):
            self.audit()
    def test_024_noncanonical_historical_catalog_denied(self):
        self.catalog.write_text(json.dumps({"schema":CATALOG,"entries":self.entries},indent=2))
        self.catalog_sha=hashbytes(self.catalog.read_bytes())
        with self.assertRaisesRegex(Hold,"schema or capacity"):
            self.audit()
if __name__=="__main__":unittest.main(verbosity=2)
