"""CONVERGENCE-032: fail-closed local checkpoint and hard-exit recovery.

The checkpoint is a SECOND LOCAL FILE, not independent witness custody.
No silent reconciliation of a committed DB whose checkpoint was not written.
"""
import hashlib,json,os,sys,tempfile
from pathlib import Path
from registry031 import Registry,GENESIS,Hold,check_sha

SCHEMA="convergence.local-highwater/032"
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()

def checkpoint_body(count,tip):
    if type(count)!=int or count<0:raise Hold("032 invalid count")
    check_sha(tip)
    return {"schema":SCHEMA,"count":count,"tip":tip}

def write_checkpoint(path,state):
    """Best-effort crash-safe local atomic file replacement."""
    path=Path(path)
    if path.is_symlink():raise Hold("032 checkpoint path symlink")
    if not path.parent.is_dir():raise Hold("032 checkpoint parent missing")
    body=canonical(checkpoint_body(state["count"],state["tip"]))
    fd,tmp=tempfile.mkstemp(prefix=".checkpoint032-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(body);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        # Directory fsync where supported, for rename durability.
        flags=os.O_RDONLY|getattr(os,"O_DIRECTORY",0)
        dfd=os.open(path.parent,flags)
        try:os.fsync(dfd)
        finally:os.close(dfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return hashlib.sha256(body).hexdigest()

def read_checkpoint(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise Hold("032 highwater checkpoint missing")
    raw=path.read_bytes()
    if len(raw)>1024:raise Hold("032 oversized highwater")
    try:o=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise Hold("032 malformed highwater") from exc
    if type(o)!=dict or set(o)!={"schema","count","tip"} or o.get("schema")!=SCHEMA:
        raise Hold("032 malformed highwater schema")
    if canonical(checkpoint_body(o["count"],o["tip"]))!=raw:
        raise Hold("032 noncanonical highwater")
    return o

def recover(dbpath,checkpoint_path):
    pin=read_checkpoint(checkpoint_path)
    with Registry(dbpath) as r:
        actual=r.audit()  # Check entire retained hash succession.
    if actual!={"count":pin["count"],"tip":pin["tip"]}:
        raise Hold("032 highwater divergence: HOLD; never auto-advance or roll back")
    return actual

def initialize(dbpath,checkpoint_path):
    if Path(checkpoint_path).exists():raise Hold("032 checkpoint already exists")
    with Registry(dbpath) as r:
        state=r.audit(GENESIS)
        if state["count"]!=0:raise Hold("032 cannot initialize nonempty registry")
    return write_checkpoint(checkpoint_path,state)

def admit(dbpath,checkpoint_path,source,source_pin,cert,cert_pin,nonce,
          failpoint="none",count=6,dimension=32,individual_rank=29):
    if failpoint not in ("none","before_commit","after_commit","after_checkpoint"):
        raise Hold("032 invalid failpoint")
    previous=recover(dbpath,checkpoint_path)
    with Registry(dbpath) as r:
        if failpoint=="before_commit":
            # Same Registry.admit transaction as normal; terminate before SQLite
            # COMMIT executes (trace callback fires before the SQL statement).
            def trace(sql):
                if sql.strip().upper()=="COMMIT":os._exit(71)
            r.db.set_trace_callback(trace)
        receipt=r.admit(source,source_pin,cert,cert_pin,nonce,previous["tip"],
                        count,dimension,individual_rank)
    if failpoint=="after_commit":os._exit(72)
    state={"count":previous["count"]+1,"tip":receipt["tip"]}
    write_checkpoint(checkpoint_path,state)
    if failpoint=="after_checkpoint":os._exit(73)
    if recover(dbpath,checkpoint_path)!=state:
        raise Hold("032 post-admission checkpoint disagreement")
    return {"status":"LOCAL_CHECKPOINT_CONSISTENT","receipt":receipt,
            "checkpoint":state,"external_custody":"HOLD",
            "real_power_loss_tested":False}

def main(argv):
    if len(argv)<2:return 2
    try:
        action=argv[1]
        if action=="init" and len(argv)==4:
            print(initialize(argv[2],argv[3]));return 0
        if action=="recover" and len(argv)==4:
            print(json.dumps(recover(argv[2],argv[3]),sort_keys=True));return 0
        if action=="admit" and len(argv) in (10,13):
            _,_,db,checkpoint,source,source_pin,cert,cert_pin,nonce,point=argv[:10]
            dims=tuple(int(x) for x in argv[10:]) if len(argv)==13 else (6,32,29)
            print(json.dumps(admit(db,checkpoint,source,source_pin,cert,cert_pin,nonce,point,*dims),sort_keys=True))
            return 0
        raise Hold("032 usage: init db cp | recover db cp | admit db cp src src_sha cert cert_sha nonce point")
    except (Hold,OSError,ValueError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main(sys.argv))
