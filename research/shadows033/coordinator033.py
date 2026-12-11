"""CONVERGENCE-033: fail-closed reconciliation of a simulated witness ACK.

Never self-issue a missing acknowledgment. An interrupted ACK is recovered
ONLY from exact retained witness rows and a matching original local record.
The witness database is local/test infrastructure, not independent custody.
"""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from registry031 import Registry,GENESIS as LOCAL_GENESIS
from checkpoint032 import recover as local_recover
from witness033 import Witness,GENESIS as WITNESS_GENESIS,DOMAIN,form,digest,canonical,Hold

def local_request(dbpath,checkpoint_path):
    state=local_recover(dbpath,checkpoint_path)
    if state["count"]!=1:raise Hold("033 one-receipt qualification requires exactly one local record")
    with Registry(dbpath) as reg:
        row=reg.db.execute("""SELECT ordinal,nonce,predecessor,source_sha,
            certificate_sha,commitment FROM accepted WHERE ordinal=1""").fetchone()
    if row is None or row[5]!=state["tip"]:raise Hold("033 retained local source mismatch")
    return form(row[0],row[1],row[2],row[5],row[3],row[4])

def read_ack(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise Hold("033 local acknowledgment unavailable")
    body=p.read_bytes()
    if len(body)>4096:raise Hold("033 acknowledgment too large")
    try:ack=json.loads(body)
    except (ValueError,UnicodeError) as e:raise Hold("033 malformed acknowledgment") from e
    if type(ack)!=dict or canonical(ack)!=body:
        raise Hold("033 noncanonical acknowledgment")
    return ack

def write_ack(path,ack):
    p=Path(path)
    if p.exists() or p.is_symlink():raise Hold("033 acknowledgment already exists")
    fd,temp=tempfile.mkstemp(dir=p.parent,prefix=".ack033-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(ack));f.flush();os.fsync(f.fileno())
        if p.exists():raise Hold("033 competing acknowledgment appeared")
        os.replace(temp,p)
        dfd=os.open(p.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
        try:os.fsync(dfd)
        finally:os.close(dfd)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def exact_witness_ack(witness_path,request):
    with Witness(witness_path) as w:
        state=w.audit()
        if state["count"]!=1 or state["local_tip"]!=request["local_tip"]:
            raise Hold("033 witness missing or competing retained tip")
        row=w.db.execute("""SELECT ordinal,nonce,prev_witness,request_json,
            request_sha,ack_sha FROM receipts WHERE ordinal=1""").fetchone()
    if row is None or row[0]!=1 or row[1]!=request["nonce"] or row[2]!=WITNESS_GENESIS or row[3]!=canonical(request).decode() or row[4]!=digest(request) or row[5]!=state["tip"]:
        raise Hold("033 retained original witness acknowledgment mismatch")
    return {"schema":DOMAIN,"ordinal":1,"request_sha":row[4],
            "ack_sha":row[5],"witness_tip":row[5],
            "local_tip":request["local_tip"],"external_custody":"HOLD"}

def status(db,checkpoint,witness,ackfile):
    request=local_request(db,checkpoint)
    p=Path(ackfile)
    if not p.exists():
        with Witness(witness) as w: state=w.audit()
        if state["count"]==0:return "HOLD_WITNESS_MISSING"
        exact_witness_ack(witness,request)
        return "HOLD_ACK_NOT_RETAINED"
    expected=exact_witness_ack(witness,request)
    if read_ack(ackfile)!=expected:raise Hold("033 local acknowledgment substituted")
    return "SIMULATED_ACK_MATCHED_CUSTODY_HOLD"

def submit(db,checkpoint,witness,ackfile,exit_point="none"):
    if exit_point not in ("none","after_witness_ack","after_local_ack"):
        raise Hold("033 invalid interruption point")
    request=local_request(db,checkpoint)
    if Path(ackfile).exists():raise Hold("033 finalized acknowledgment replay")
    with Witness(witness) as w:
        state=w.audit()
        if state["count"]!=0:raise Hold("033 witness already consumed: reconcile instead")
    with tempfile.TemporaryDirectory() as tmp:
        reqfile=Path(tmp)/"request.json";reqfile.write_bytes(canonical(request))
        # Real separate subprocess to exercise service boundary.
        child=subprocess.run([sys.executable,str(Path(__file__).with_name("witness033.py")),
            "ack",str(witness),str(reqfile),WITNESS_GENESIS,LOCAL_GENESIS],
            capture_output=True,text=True,timeout=15)
        if child.returncode!=0:raise Hold("033 witness refused request: "+child.stderr.strip())
    ack=exact_witness_ack(witness,request)
    if exit_point=="after_witness_ack":os._exit(81)
    write_ack(ackfile,ack)
    if exit_point=="after_local_ack":os._exit(82)
    if status(db,checkpoint,witness,ackfile)!="SIMULATED_ACK_MATCHED_CUSTODY_HOLD":
        raise Hold("033 final local acknowledgment mismatch")
    return ack

def reconcile(db,checkpoint,witness,ackfile):
    request=local_request(db,checkpoint)
    if Path(ackfile).exists():
        if status(db,checkpoint,witness,ackfile)!="SIMULATED_ACK_MATCHED_CUSTODY_HOLD":
            raise Hold("033 reconciliation mismatch")
        raise Hold("033 already reconciled")
    ack=exact_witness_ack(witness,request)
    write_ack(ackfile,ack)
    if status(db,checkpoint,witness,ackfile)!="SIMULATED_ACK_MATCHED_CUSTODY_HOLD":
        raise Hold("033 reconciliation failed")
    return ack

def cli(args):
    try:
        if len(args)<6:raise Hold("033 usage: status|submit|reconcile db checkpoint witness ack [point]")
        action,db,cp,witness,ack=args[1:6]
        if action=="status" and len(args)==6:result=status(db,cp,witness,ack)
        elif action=="submit" and len(args) in (6,7):
            result=submit(db,cp,witness,ack,args[6] if len(args)==7 else "none")
        elif action=="reconcile" and len(args)==6:result=reconcile(db,cp,witness,ack)
        else:raise Hold("033 invalid command arguments")
        print(json.dumps(result,sort_keys=True));return 0
    except (Hold,OSError,ValueError,KeyError,TypeError) as e:
        print("HOLD: "+str(e),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(cli(sys.argv))
