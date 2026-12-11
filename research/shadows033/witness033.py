"""CONVERGENCE-033: simulated separate-process witness with SQLite custody.

No cryptographic witness signatures or independent infrastructure. Witness
must be pinned to a trusted previously observed tip. A self-consistent
database without a separately retained pin does not establish finality.
"""
import hashlib,json,sqlite3,sys
from pathlib import Path

DOMAIN="convergence.simulated-witness/033"
GENESIS=hashlib.sha256(b"convergence-033-witness-genesis").hexdigest()
class Hold(ValueError):pass

def valid_sha(v):
    if type(v)!=str or len(v)!=64 or any(c not in "0123456789abcdef" for c in v):
        raise Hold("033 invalid SHA256")
    return v

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()

def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()

def form(ordinal,nonce,local_prev,local_tip,source_sha,cert_sha):
    if type(ordinal)!=int or ordinal<1:raise Hold("033 invalid ordinal")
    if type(nonce)!=str or len(nonce)<16 or len(nonce)>128 or not all(c.isalnum() or c in "_-" for c in nonce):
        raise Hold("033 invalid nonce")
    for x in (local_prev,local_tip,source_sha,cert_sha):valid_sha(x)
    if local_prev==local_tip:raise Hold("033 unchanged local source tip")
    return {"domain":DOMAIN,"ordinal":ordinal,"nonce":nonce,"local_prev":local_prev,
            "local_tip":local_tip,"source_sha":source_sha,"cert_sha":cert_sha}

class Witness:
    def __init__(self,path):
        self.path=Path(path)
        if self.path.is_symlink():raise Hold("033 witness database symlink")
        self.db=sqlite3.connect(str(self.path),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS receipts(
          ordinal INTEGER PRIMARY KEY, nonce TEXT NOT NULL UNIQUE,
          prev_witness TEXT NOT NULL, request_json TEXT NOT NULL,
          request_sha TEXT NOT NULL UNIQUE, ack_sha TEXT NOT NULL UNIQUE
        )""")
    def close(self):self.db.close()
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
    def audit(self):
        rows=self.db.execute("SELECT ordinal,nonce,prev_witness,request_json,request_sha,ack_sha FROM receipts ORDER BY ordinal").fetchall()
        wprev=GENESIS; lprev=None
        for index,(ordinal,nonce,prior,blob,rhash,ack) in enumerate(rows,1):
            if ordinal!=index or prior!=wprev or type(blob)!=str:
                raise Hold("033 witness predecessor discontinuity")
            try:request=json.loads(blob)
            except (ValueError,TypeError) as e:raise Hold("033 corrupt witness request") from e
            if canonical(request).decode()!=blob or set(request)!=set(form(ordinal,nonce,request["local_prev"],request["local_tip"],request["source_sha"],request["cert_sha"])):
                raise Hold("033 noncanonical witness request")
            if request!=form(ordinal,nonce,request["local_prev"],request["local_tip"],request["source_sha"],request["cert_sha"]):
                raise Hold("033 witness request mismatch")
            if lprev is not None and request["local_prev"]!=lprev:
                raise Hold("033 local tip succession discontinuity")
            if rhash!=digest(request):raise Hold("033 witness request hash tampered")
            expected=digest({"domain":DOMAIN,"ordinal":ordinal,"prev_witness":prior,"request_sha":rhash})
            if ack!=expected:raise Hold("033 witness acknowledgment tampered")
            wprev=ack;lprev=request["local_tip"]
        return {"count":len(rows),"tip":wprev,"local_tip":lprev}
    def acknowledge(self,request,expected_witness_tip,expected_local_tip):
        valid_sha(expected_witness_tip);valid_sha(expected_local_tip)
        if type(request)!=dict or set(request)!=set(form(
            request.get("ordinal"),request.get("nonce"),request.get("local_prev"),
            request.get("local_tip"),request.get("source_sha"),request.get("cert_sha"))):
            raise Hold("033 malformed request")
        body=form(**request) if "domain" not in request else {
            **form(request["ordinal"],request["nonce"],request["local_prev"],request["local_tip"],
                   request["source_sha"],request["cert_sha"])}
        if request!=body:raise Hold("033 request changed")
        rhash=digest(body)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit()
            if state["tip"]!=expected_witness_tip:
                raise Hold("033 stale/competing witness checkpoint")
            if state["count"]>0 and state["local_tip"]!=expected_local_tip:
                raise Hold("033 stale/competing local checkpoint")
            if body["local_prev"]!=expected_local_tip or body["ordinal"]!=state["count"]+1:
                raise Hold("033 local predecessor/ordinal conflict")
            if self.db.execute("SELECT 1 FROM receipts WHERE nonce=? OR request_sha=?",
                               (body["nonce"],rhash)).fetchone():
                raise Hold("033 nonce/request replay rejected")
            ack=digest({"domain":DOMAIN,"ordinal":body["ordinal"],
                        "prev_witness":state["tip"],"request_sha":rhash})
            self.db.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?)",
                            (body["ordinal"],body["nonce"],state["tip"],canonical(body).decode(),rhash,ack))
            self.db.execute("COMMIT")
            return {"schema":DOMAIN,"ordinal":body["ordinal"],"request_sha":rhash,
                    "ack_sha":ack,"witness_tip":ack,"local_tip":body["local_tip"],
                    "external_custody":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise

def cli(argv):
    if len(argv)!=6 or argv[1]!="ack":
        print("HOLD: witness033.py ack DB request.json previous_witness previous_local",file=sys.stderr)
        return 2
    try:
        body=json.loads(Path(argv[3]).read_bytes())
        with Witness(argv[2]) as w:
            print(json.dumps(w.acknowledge(body,argv[4],argv[5]),sort_keys=True))
        return 0
    except (Hold,ValueError,OSError,KeyError,TypeError) as e:
        print("HOLD: "+str(e),file=sys.stderr);return 2

if __name__=="__main__":sys.exit(cli(sys.argv))
