"""BRACE v59: independently pinned evidence provenance reconciliation.
Read-only; two distinct independently supplied pin ledgers and a claimant manifest.
This tests agreement and detects equivocation; does not prove pin-source independence.
"""
import hashlib,json,re,sys
from pathlib import Path
from brace_evidence_intake_v58 import inspect as inspect_v58,canon,ROLES,FIELDS
HEX=re.compile(r"^[a-f0-9]{64}$")
def deny(msg): raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+msg)
def ck(ok,msg):
    if not ok: deny(msg)
def parse(text):
    try: value=json.loads(text)
    except Exception: deny("invalid JSON")
    ck(canon(value)==text,"noncanonical provenance")
    return value
def reconcile(manifest_text,pin_a_text,pin_b_text,anchor_text):
    a=parse(pin_a_text);b=parse(pin_b_text);anchor=parse(anchor_text)
    ck(type(anchor)==dict and set(anchor)=={"domain","sha256","registryTip","consumptionTip","challenge","epoch","sourceOperators"},
       "invalid separately retained anchor")
    ck(anchor["domain"]=="BRACE/INDEPENDENT-PROVENANCE/v59","anchor domain")
    ck(type(anchor["sha256"])==dict and set(anchor["sha256"])=={"source-a","source-b"},
       "missing independently caller-pinned ledger digests")
    for label,value in (("source-a",pin_a_text),("source-b",pin_b_text)):
        h=anchor["sha256"][label]
        ck(type(h)==str and HEX.fullmatch(h) is not None and
           hashlib.sha256(value.encode()).hexdigest()==h,"pin ledger changed or untrusted")
    ck(a==b,"independently pinned ledgers equivocate")
    ck(anchor["registryTip"]==a["registryTip"] and
       anchor["consumptionTip"]==a["consumptionTip"] and
       anchor["challenge"]==a["challenge"] and anchor["epoch"]==a["epoch"],
       "caller provenance anchor contradicts highwater")
    ops=anchor["sourceOperators"]
    ck(type(ops)==dict and set(ops)=={"source-a","source-b"} and
       all(type(v)==str and re.fullmatch(r"[a-z][a-z0-9-]{2,63}",v) for v in ops.values()) and
       ops["source-a"]!=ops["source-b"],"claimed source operators not distinct")
    result=inspect_v58(manifest_text,pin_a_text)
    ck(result["externalFinality"]=="HOLD" and result["filesVerified"]==14,
       "incomplete v58 original readback")
    return {"status":"TWO_PIN_LEDGERS_AGREE_ON_EXACT_ORIGINALS_FINALITY_HOLD",
       "pinnedLedgersCompared":2,"localOriginalsRead":14,
       "claimedSeparatePinOperators":2,"pinOperatorIndependenceProven":False,
       "legalCustodyVerified":False,"physicalColdRecoveryProven":False,
       "externalFinality":"HOLD"}
if __name__=="__main__":
    try:
        ck(len(sys.argv)==5,"usage: v59 candidate pin-a pin-b separately-retained-anchor")
        text=[Path(x).read_text(encoding="utf-8") for x in sys.argv[1:]]
        print(canon(reconcile(*text)))
    except Exception as exc:
        print(str(exc),file=sys.stderr);sys.exit(1)
