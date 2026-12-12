#!/usr/bin/env python3
"""BRACE v58: offline evidence acquisition checker (no enrollment or finality).
Validates independently supplied SHA-256 pins against local evidence originals.
Does not certify real-world control, timestamp, power loss or witness independence.
"""
import hashlib,json,os,re,sys
from pathlib import Path
FIELDS=("identity","authority","retention","power_cycle","restore","replay_rejection","witness")
ROLES=("custodian-a","custodian-b")
H=re.compile(r"^[0-9a-f]{64}$")
def canon(v): return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def fail(s): raise ValueError("{{ why? [[ d i d (( u stop )) ]] }}: "+s)
def check(x,s):
    if not x: fail(s)
def exact(x,ks):
    check(type(x)==dict and set(x)==set(ks),"unexpected manifest fields")
def streamhash(path):
    h=hashlib.sha256()
    with open(path,"rb") as fd:
        while True:
            b=fd.read(65536)
            if not b: break
            h.update(b)
    return h.hexdigest()
def inspect(manifest_text,pin_text):
    check(type(manifest_text)==str and len(manifest_text.encode())<=65536,"manifest too large")
    check(type(pin_text)==str and len(pin_text.encode())<=65536,"pins too large")
    try: m=json.loads(manifest_text);p=json.loads(pin_text)
    except Exception: fail("invalid JSON")
    check(canon(m)==manifest_text and canon(p)==pin_text,"noncanonical JSON")
    exact(m,("domain","registryTip","consumptionTip","challenge","epoch","custodians"))
    exact(p,("domain","registryTip","consumptionTip","challenge","epoch","sha256"))
    check(m["domain"]=="BRACE/RECOVERY-EVIDENCE/v58" and
          p["domain"]=="BRACE/INDEPENDENT-PINS/v58","domain mismatch")
    for name in ("registryTip","consumptionTip"):
        check(type(m[name])==str and H.fullmatch(m[name]) is not None and
              m[name]==p[name],"caller highwater mismatch")
    check(type(m["challenge"])==str and 24<=len(m["challenge"])<=128 and
          m["challenge"]==p["challenge"],"caller challenge mismatch")
    check(type(m["epoch"])==int and 1<=m["epoch"]<=1311 and m["epoch"]==p["epoch"],
          "caller epoch mismatch")
    exact(m["custodians"],ROLES);exact(p["sha256"],ROLES)
    used_files=set();used_digests=set();organizations=set();roots=set();observed=[]
    for role in ROLES:
        c=m["custodians"][role];pins=p["sha256"][role]
        exact(c,("organization","signerFingerprint","files"))
        exact(c["files"],FIELDS);exact(pins,FIELDS)
        check(type(c["organization"])==str and
              re.fullmatch(r"[a-z][a-z0-9-]{2,63}",c["organization"]) is not None,
              "organization identifier invalid")
        check(type(c["signerFingerprint"])==str and
              H.fullmatch(c["signerFingerprint"]) is not None,"signer fingerprint invalid")
        check(c["organization"] not in organizations and
              c["signerFingerprint"] not in roots,"duplicate claimed organization or signer")
        organizations.add(c["organization"]);roots.add(c["signerFingerprint"])
        for kind in FIELDS:
            filename=c["files"][kind];digest=pins[kind]
            check(type(filename)==str and filename and type(digest)==str and
                  H.fullmatch(digest) is not None,"missing pinned evidence")
            path=Path(filename)
            check(not path.is_symlink() and path.is_file(),"unavailable or symlink evidence")
            resolved=path.resolve(strict=True)
            check(str(resolved) not in used_files and digest not in used_digests,
                  "duplicate evidence path or digest")
            used_files.add(str(resolved));used_digests.add(digest)
            check(0<resolved.stat().st_size<=1048576,"evidence size invalid")
            check(streamhash(resolved)==digest,"pinned evidence original mismatch")
            observed.append({"role":role,"kind":kind,"sha256":digest})
    return {"status":"OFFLINE_EVIDENCE_BYTES_SCREENED_FINALITY_HOLD",
            "filesVerified":len(observed),"observed":observed,
            "identityExternallyVerified":False,"witnessIndependenceProven":False,
            "powerCycleObserved":False,"durableRemoteReplayVerified":False,
            "externalFinality":"HOLD"}
if __name__=="__main__":
    try:
        check(len(sys.argv)==3,"usage: verifier candidate.json independent-pins.json")
        m=Path(sys.argv[1]).read_text(encoding="utf-8")
        p=Path(sys.argv[2]).read_text(encoding="utf-8")
        print(canon(inspect(m,p)))
    except Exception as e:
        print(str(e),file=sys.stderr);sys.exit(1)
