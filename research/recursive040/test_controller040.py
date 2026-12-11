"""CONVERGENCE-040: bounded RSI, identity separation and time gates."""
import unittest
from controller040 import Controller,Bound,Hold,SECTIONS,TIME,CYCLE,OBSERVATION
A="a"*64;B="b"*64;C="c"*64;D="d"*64
CLOCK={"calendar":{"year":2026,"month":12,"day":11},
       "clock":{"hour":7,"minute":55,"second":0},
       "angle":{"degree":0,"arcminute":0,"arcsecond":0}}
CYCLE_MAP={key:key for key in CYCLE}
REFLECT={"receive":"observed","mirror":"counterfactual, not proof","reflect":"compare evidence"}
VOTES={"define_self":True,"fine_self":True,"others_not_self":True}

class Controller040Tests(unittest.TestCase):
    def setUp(self):
        self.c=Controller(A)
        self.c.observe("self-agent","external_a",B,{"signal":"first"})
        self.c.observe("self-agent","external_b",C,{"signal":"second"})
    def proposal(self,**kw):
        data={"proposal_id":"improve_0001","baseline_sha":A,
              "change":{"description":"observation-only evaluation candidate","candidate_sha":D},
              "evidence_ordinals":[1,2],"time_map":CLOCK,
              "cycle_map":CYCLE_MAP,"reflection":REFLECT}
        data.update(kw)
        return self.c.propose(**data)
    def test_001_three_tier_section_layout(self):
        self.assertEqual(tuple(SECTIONS),("brace","box","toroid"))
        self.assertTrue(all(len(x["sections"])==3 for x in SECTIONS.values()))
    def test_002_nine_temporal_coordinates(self):
        self.assertEqual(sum(map(len,TIME.values())),9)
    def test_003_past_present_future_and_mirror(self):
        self.assertEqual(len(CYCLE),3);self.assertEqual(len(OBSERVATION),3)
    def test_004_bounded_plan_acceptance_never_executes(self):
        self.proposal()
        result=self.c.evaluate("improve_0001",VOTES,A)
        self.assertEqual(result["execution"],"NOT_EXECUTED")
        self.assertEqual(self.c.status()["baseline_sha"],A)
        self.assertFalse(self.c.status()["self_modified"])
    def test_005_stale_baseline_rejected(self):
        with self.assertRaisesRegex(Hold,"stale self baseline"):
            self.proposal(baseline_sha=B)
    def test_006_same_origin_observation_denied(self):
        with self.assertRaisesRegex(Hold,"masquerade"):
            self.c.observe("same_origin","same_origin",B,{})
    def test_007_single_origin_evidence_denied(self):
        self.c.observe("self-agent","external_a",D,{"signal":3})
        with self.assertRaisesRegex(Hold,"independently originated"):
            self.proposal(evidence_ordinals=[1,3])
    def test_008_same_source_digest_denied(self):
        self.c.observe("self-agent","external_c",B,{"signal":3})
        with self.assertRaisesRegex(Hold,"source-distinct"):
            self.proposal(evidence_ordinals=[1,3])
    def test_009_missing_temporal_coordinate_denied(self):
        broken={k:dict(v) for k,v in CLOCK.items()}
        broken["angle"].pop("arcsecond")
        with self.assertRaisesRegex(Hold,"nine-coordinate"):
            self.proposal(time_map=broken)
    def test_010_invalid_temporal_values_denied(self):
        broken={k:dict(v) for k,v in CLOCK.items()}
        broken["clock"]["hour"]="seven"
        with self.assertRaisesRegex(Hold,"noninteger"):
            self.proposal(time_map=broken)
    def test_011_missing_memory_phase_denied(self):
        with self.assertRaisesRegex(Hold,"past/present/future"):
            self.proposal(cycle_map={"past_reads":"past"})
    def test_012_missing_reflection_denied(self):
        with self.assertRaisesRegex(Hold,"receive/mirror/reflect"):
            self.proposal(reflection={"receive":"yes"})
    def test_013_triple_gate_veto(self):
        self.proposal()
        bad=dict(VOTES);bad["others_not_self"]=False
        with self.assertRaisesRegex(Hold,"triple gate veto"):
            self.c.evaluate("improve_0001",bad,A)
        self.assertEqual(self.c.epoch,0)
    def test_014_consumed_proposal_replay_denied(self):
        self.proposal();self.c.evaluate("improve_0001",VOTES,A)
        with self.assertRaisesRegex(Hold,"consumed proposal"):
            self.c.evaluate("improve_0001",VOTES,A)
    def test_015_epoch_ceiling(self):
        self.c.bounds.max_epochs=1
        self.proposal();self.c.evaluate("improve_0001",VOTES,A)
        with self.assertRaisesRegex(Hold,"recursion bound exhausted"):
            self.proposal(proposal_id="improve_0002")
    def test_016_observation_capacity(self):
        self.c.bounds.max_observations=2
        with self.assertRaisesRegex(Hold,"observation capacity"):
            self.c.observe("self-agent","external_c",D,{})
    def test_017_proposal_capacity(self):
        self.c.bounds.max_proposals=1
        self.proposal()
        with self.assertRaisesRegex(Hold,"recursion bound exhausted"):
            self.proposal(proposal_id="improve_0002")
    def test_018_oversized_payload_denied(self):
        self.c.bounds.max_payload_bytes=32
        with self.assertRaisesRegex(Hold,"over ceiling"):
            self.c.observe("self-agent","external_c",D,{"large":"x"*100})
    def test_019_duplicate_proposal_denied(self):
        self.proposal()
        with self.assertRaisesRegex(Hold,"proposal replay"):
            self.proposal()
    def test_020_competing_temporal_successor_denied(self):
        self.proposal()
        self.proposal(proposal_id="improve_0002",change={"description":"another","candidate_sha":B})
        self.c.evaluate("improve_0001",VOTES,A)
        with self.assertRaisesRegex(Hold,"competing temporal successor"):
            self.c.evaluate("improve_0002",VOTES,A)
    def test_021_false_highwater_denied(self):
        self.proposal()
        with self.assertRaisesRegex(Hold,"highwater baseline rollback"):
            self.c.evaluate("improve_0001",VOTES,B)
    def test_022_exact_capacity_schema(self):
        with self.assertRaisesRegex(Hold,"invalid capacity bound"):
            Bound(max_epochs=-1)
    def test_023_empty_observation_cannot_prove_change(self):
        c=Controller(A)
        with self.assertRaisesRegex(Hold,"at least two"):
            c.propose("proposal_0001",A,{"description":"candidate","candidate_sha":B},
                      [],CLOCK,CYCLE_MAP,REFLECT)
    def test_024_accepted_receipt_is_hash_bound(self):
        self.proposal()
        receipt=self.c.evaluate("improve_0001",VOTES,A)
        self.assertEqual(len(receipt["receipt_sha"]),64)
        self.assertEqual(receipt["external_custody"],"HOLD")
if __name__=="__main__":unittest.main(verbosity=2)
