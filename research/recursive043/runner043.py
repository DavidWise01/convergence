"""CONVERGENCE-043 deterministic fixture producer and exact comparison CLI.

This runs bounded lookup JSON only. It does not execute candidate code.
"""
import json,platform,sys
from pathlib import Path
from controller040 import Controller,CYCLE
from evaluation041 import evaluate,canonical,sha
from compare043 import DOMAIN,compare,Hold

TIME={"calendar":{"year":2026,"month":12,"day":11},
      "clock":{"hour":8,"minute":30,"second":0},
      "angle":{"degree":0,"arcminute":0,"arcsecond":0}}
MEMORY={key:key for key in CYCLE}
MIRROR={"receive":"observe fixed evidence",
        "mirror":"compare expected results",
        "reflect":"admit only reproduced improvement"}
VOTES={"define_self":True,"fine_self":True,"others_not_self":True}

def produce(environment,folder):
    version=".".join(map(str,sys.version_info[:3]))
    if (sys.version_info.major,sys.version_info.minor) not in ((3,12),(3,13)):
        raise Hold("043 producer requires Python 3.12 or 3.13")
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    base=folder/"baseline.json";candidate=folder/"candidate.json";cases=folder/"cases.json"
    base.write_bytes(canonical({"schema":"convergence.lookup-function/041",
                                "outputs":{"critical":1,"gain":0}}))
    candidate.write_bytes(canonical({"schema":"convergence.lookup-function/041",
                                     "outputs":{"critical":1,"gain":3}}))
    cases.write_bytes(canonical({"schema":"convergence.test-cases/041","cases":[
        {"name":"critical_control","input":"critical","expected":1,"critical":True},
        {"name":"noncritical_gain","input":"gain","expected":3,"critical":False}]}))
    parent_sha=sha(base.read_bytes());new_sha=sha(candidate.read_bytes())
    test_sha=sha(cases.read_bytes())
    controller=Controller(parent_sha)
    controller.observe("internal_self","external_alpha","a"*64,{"signal":"one"})
    controller.observe("internal_self","external_beta","b"*64,{"signal":"two"})
    controller.propose("proposal_043",parent_sha,
       {"description":"bounded candidate reproduction","candidate_sha":new_sha},
       [1,2],TIME,MEMORY,MIRROR)
    controller.evaluate("proposal_043",VOTES,parent_sha)
    result=evaluate(controller,"proposal_043",base,candidate,cases,test_sha)
    record_bytes=canonical(result)
    (folder/"evaluation.json").write_bytes(record_bytes)
    manifest={"schema":DOMAIN,"environment":environment,
              "implementation":platform.python_implementation(),
              "python_version":version,"evaluation_sha256":sha(record_bytes),
              "evaluation_digest":result["evidence_sha"]}
    (folder/"manifest.json").write_bytes(canonical(manifest))
    return manifest

def main(argv):
    try:
        if len(argv)==4 and argv[1]=="produce":
            print(json.dumps(produce(argv[2],argv[3]),sort_keys=True));return 0
        if len(argv)==5 and argv[1]=="compare":
            result=compare(argv[2],argv[3])
            p=Path(argv[4]);p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(canonical(result))
            print(json.dumps(result,sort_keys=True))
            return 0 if result["qualified"] else 3
        raise Hold("043 usage: produce ENV OUTDIR | compare DIR_A DIR_B OUTPUT_JSON")
    except (Hold,OSError,ValueError,KeyError,TypeError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main(sys.argv))
