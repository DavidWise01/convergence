"""CONVERGENCE-040: bounded 3x3x3 recursive self-improvement controller.

Observation only; proposals NEVER edit code, prompts, policies or runtime.
Braces: i = self. Boxes: id = time/memory. Toroids: sid = other boundary.
A proposed refinement moves to accepted only with exact baseline,
independent evidence, three explicit gate votes and monotone local epoch.
No automatically generated success claims or authority transfer.
"""
import hashlib,json,re
from dataclasses import dataclass,field

DOMAIN="convergence.recursive-self-improvement/040"
SECTIONS={
 "brace":{"identity":"i","sections":("define_self","refine_self","fine_self")},
 "box":{"identity":"id","sections":("define_self_time","nested_time","past_present_future")},
 "toroid":{"identity":"sid","sections":("self_to_others","receive_mirror_reflect","others_not_self")},
}
TIME={
 "calendar":("year","month","day"),
 "clock":("hour","minute","second"),
 "angle":("degree","arcminute","arcsecond"),
}
CYCLE=("past_reads","present_lives","future_writes")
OBSERVATION=("receive","mirror","reflect")
HEX=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_-]{8,96}\Z")
class Hold(ValueError):pass

def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def exact_sha(value):
    if type(value)!=str or HEX.fullmatch(value) is None:raise Hold("040 missing exact SHA256")
    return value
def identifier(value):
    if type(value)!=str or ID.fullmatch(value) is None:raise Hold("040 invalid identifier")
    return value

@dataclass
class Bound:
    max_epochs:int=9
    max_proposals:int=27
    max_observations:int=81
    max_payload_bytes:int=4096
    def __post_init__(self):
        for name,value in vars(self).items():
            if type(value)!=int or value<1 or value>100000:
                raise Hold("040 invalid capacity bound")

@dataclass
class Controller:
    baseline_sha:str
    bounds:Bound=field(default_factory=Bound)
    epoch:int=0
    proposals:list=field(default_factory=list)
    observations:list=field(default_factory=list)
    history:list=field(default_factory=list)
    def __post_init__(self):exact_sha(self.baseline_sha)
    def layout(self):
        return {"domain":DOMAIN,"tiers":SECTIONS,"time":TIME,
                "cycle":CYCLE,"external":OBSERVATION,
                "boundary":"others != self","permission":"proposal-only",
                "bounds":vars(self.bounds)}
    def observe(self,observer,origin,source_sha,payload):
        identifier(observer);identifier(origin);exact_sha(source_sha)
        if len(self.observations)>=self.bounds.max_observations:
            raise Hold("040 observation capacity reached")
        if type(payload)!=dict or len(canonical(payload))>self.bounds.max_payload_bytes:
            raise Hold("040 observation payload invalid or over ceiling")
        if origin==observer:
            raise Hold("040 other observation cannot masquerade as self")
        record={"ordinal":len(self.observations)+1,"observer":observer,
                "origin":origin,"source_sha":source_sha,
                "payload_sha":digest(payload)}
        self.observations.append(record)
        return dict(record)
    def propose(self,proposal_id,baseline_sha,change,evidence_ordinals,
                time_map,cycle_map,reflection):
        identifier(proposal_id);exact_sha(baseline_sha)
        if self.epoch>=self.bounds.max_epochs or len(self.proposals)>=self.bounds.max_proposals:
            raise Hold("040 recursion bound exhausted")
        if baseline_sha!=self.baseline_sha:
            raise Hold("040 stale self baseline")
        if any(p["id"]==proposal_id for p in self.proposals):
            raise Hold("040 proposal replay")
        if type(change)!=dict or len(canonical(change))>self.bounds.max_payload_bytes:
            raise Hold("040 invalid proposed change")
        if set(change)!={"description","candidate_sha"} or type(change["description"])!=str:
            raise Hold("040 change is not an exact bounded proposal")
        exact_sha(change["candidate_sha"])
        if change["candidate_sha"]==baseline_sha:
            raise Hold("040 unchanged candidate")
        if type(time_map)!=dict or set(time_map)!=set(TIME):
            raise Hold("040 missing time layer")
        if any(type(v)!=dict or set(v)!=set(keys) for name,keys in TIME.items()
               for v in [time_map[name]]):
            raise Hold("040 incomplete nine-coordinate time")
        if any(type(item)!=int or item<0 for v in time_map.values() for item in v.values()):
            raise Hold("040 noninteger time coordinate")
        if type(cycle_map)!=dict or set(cycle_map)!=set(CYCLE):
            raise Hold("040 incomplete past/present/future")
        if (type(reflection)!=dict or set(reflection)!=set(OBSERVATION) or
            any(type(v)!=str or not v for v in reflection.values())):
            raise Hold("040 receive/mirror/reflect incomplete")
        if type(evidence_ordinals)!=list or len(evidence_ordinals)<2 or len(set(evidence_ordinals))!=len(evidence_ordinals):
            raise Hold("040 require at least two distinct observations")
        if any(type(i)!=int or not 1<=i<=len(self.observations) for i in evidence_ordinals):
            raise Hold("040 unavailable observation")
        evidence=[self.observations[i-1] for i in evidence_ordinals]
        if len({e["origin"] for e in evidence})<2:
            raise Hold("040 evidence not independently originated")
        if len({e["source_sha"] for e in evidence})<2:
            raise Hold("040 evidence not source-distinct")
        record={"id":proposal_id,"parent":baseline_sha,"epoch_candidate":self.epoch+1,
                "candidate_sha":change["candidate_sha"],"change_sha":digest(change),
                "evidence":evidence_ordinals,"time_sha":digest(time_map),
                "cycle_sha":digest(cycle_map),"reflection_sha":digest(reflection),
                "status":"PENDING"}
        self.proposals.append(record)
        return dict(record)
    def evaluate(self,proposal_id,gate_votes,expected_baseline):
        """Accept a *plan*, not a live code or model alteration."""
        identifier(proposal_id);exact_sha(expected_baseline)
        if expected_baseline!=self.baseline_sha:raise Hold("040 highwater baseline rollback")
        selected=[p for p in self.proposals if p["id"]==proposal_id]
        if len(selected)!=1 or selected[0]["status"]!="PENDING":
            raise Hold("040 missing or consumed proposal")
        p=selected[0]
        if p["parent"]!=self.baseline_sha or p["epoch_candidate"]!=self.epoch+1:
            raise Hold("040 competing temporal successor")
        if (type(gate_votes)!=dict or set(gate_votes)!={
            "define_self","fine_self","others_not_self"} or
            any(type(v)!=bool or not v for v in gate_votes.values())):
            raise Hold("040 triple gate veto")
        if self.epoch>=self.bounds.max_epochs:raise Hold("040 epoch ceiling")
        p["status"]="ACCEPTED_AS_PLAN"
        self.epoch+=1
        receipt={"domain":DOMAIN,"epoch":self.epoch,"proposal_id":proposal_id,
                 "previous_sha":self.baseline_sha,"candidate_sha":p["candidate_sha"],
                 "evidence":list(p["evidence"]),"gates":gate_votes,
                 "execution":"NOT_EXECUTED","external_custody":"HOLD"}
        self.history.append({**receipt,"receipt_sha":digest(receipt)})
        # Accepted plan is not execution: baseline remains unchanged.
        return dict(self.history[-1])
    def status(self):
        return {"epoch":self.epoch,"baseline_sha":self.baseline_sha,
                "proposals":len(self.proposals),"observations":len(self.observations),
                "accepted_plans":len(self.history),"self_modified":False,
                "external_finality":"HOLD"}
