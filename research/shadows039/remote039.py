"""CONVERGENCE-039 authenticated HTTPS retrieval and evidence retention.

Remote fetch is real HTTPS, not claimed independently governed custody.
Fail closed: exact allowlisted hosts, HTTPS, no redirects, byte ceilings, SHA pins.
Loopback HTTP exists only for deterministic local integration tests.
"""
import hashlib,ipaddress,json,re,sqlite3,ssl,sys,urllib.error,urllib.parse,urllib.request
from pathlib import Path
from enrollment037 import Hold,canonical,digest,pin,verify as verify037,read_pinned
from publication038 import SCHEMA as SNAPSHOT_SCHEMA,GENESIS as PREVIOUS_GENESIS

DOMAIN="convergence.remote-readback/039"
GENESIS=digest(b"CONVERGENCE-039/remote-evidence-genesis")
NONCE=re.compile(r"[A-Za-z0-9_-]{16,128}\Z")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise Hold("039 redirect forbidden")

def address(url,allowed_hosts,allow_loopback_http=False):
    if type(url)!=str or len(url)>2048:
        raise Hold("039 invalid URL")
    try:u=urllib.parse.urlsplit(url)
    except ValueError as exc:raise Hold("039 malformed URL") from exc
    host=u.hostname
    if (not host or type(allowed_hosts) not in (list,tuple,set,frozenset) or
        not allowed_hosts or host not in allowed_hosts or u.username is not None or
        u.password is not None or u.fragment or not u.path.startswith("/") or
        "\\" in url or u.query or u.path.startswith("//")):
        raise Hold("039 untrusted URL host or form")
    try:port=u.port
    except ValueError as exc:raise Hold("039 invalid port") from exc
    if u.scheme!="https":
        if not (allow_loopback_http and u.scheme=="http" and
                ipaddress.ip_address(host).is_loopback):
            raise Hold("039 HTTPS required")
    elif port not in (None,443):
        raise Hold("039 unexpected HTTPS port")
    if u.scheme=="https":
        try:
            if ipaddress.ip_address(host).is_loopback or ipaddress.ip_address(host).is_private:
                raise Hold("039 private HTTPS address refused")
        except ValueError:pass
    return u

def fetch_pinned(url,expected,allowed_hosts,allow_loopback_http=False,max_bytes=2_000_000):
    pin(expected)
    address(url,allowed_hosts,allow_loopback_http)
    opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request=urllib.request.Request(url,headers={"User-Agent":"CONVERGENCE-039/1","Accept":"application/octet-stream"},method="GET")
    try:
        with opener.open(request,timeout=10) as response:
            if response.status!=200:raise Hold("039 remote HTTP status not 200")
            size=response.headers.get("Content-Length")
            if size is not None and (not size.isdecimal() or int(size)>max_bytes):
                raise Hold("039 remote Content-Length invalid or over ceiling")
            body=response.read(max_bytes+1)
    except Hold:raise
    except (urllib.error.HTTPError,urllib.error.URLError,TimeoutError,OSError) as exc:
        raise Hold("039 remote retrieval failed") from exc
    if len(body)>max_bytes:raise Hold("039 remote body exceeds ceiling")
    if digest(body)!=expected:raise Hold("039 remote SHA-256 mismatch")
    return body

def compare_remote(url_a,pin_a,url_b,pin_b,receipt_path,receipt_sha,
                   hosts_a,hosts_b,allow_loopback_http=False):
    if url_a==url_b:
        raise Hold("039 distinct remote resource URLs required")
    ua=address(url_a,hosts_a,allow_loopback_http)
    ub=address(url_b,hosts_b,allow_loopback_http)
    body_a=fetch_pinned(url_a,pin_a,hosts_a,allow_loopback_http)
    body_b=fetch_pinned(url_b,pin_b,hosts_b,allow_loopback_http)
    if body_a!=body_b or pin_a!=pin_b:
        raise Hold("039 competing remote publication bytes")
    original=read_pinned(receipt_path,receipt_sha,"original signed receipt",2_000_000)
    if body_a!=original:
        raise Hold("039 remote publication differs from original signed receipt")
    return {"receipt_sha256":receipt_sha,"retrieval_a_sha256":pin_a,
            "retrieval_b_sha256":pin_b,
            "url_a":url_a,"url_b":url_b,
            "claimed_separate_origin_hosts":ua.hostname!=ub.hostname,
            "trust_domain_independence":"UNVERIFIED"}

def qualify(enroll,enroll_sha,receipt,receipt_sha,source,source_sha,cert,cert_sha,
            authority_tip,checkpoint_tip,nonce,url_a,pin_a,url_b,pin_b,
            hosts_a,hosts_b,allow_loopback_http=False):
    proof=verify037(enroll,enroll_sha,receipt,receipt_sha,source,source_sha,cert,cert_sha,
                    authority_tip,checkpoint_tip,nonce)
    readbacks=compare_remote(url_a,pin_a,url_b,pin_b,receipt,receipt_sha,
                             hosts_a,hosts_b,allow_loopback_http)
    return {"status":"PINNED_HTTPS_READBACK_MATCHED",
            "proof_037":proof["status"],"evidence":readbacks,
            "independent_custody":"HOLD","external_finality":"HOLD",
            "original_HJC125":"HOLD"}

class Evidence:
    def __init__(self,path):
        p=Path(path)
        if p.is_symlink():raise Hold("039 ledger symlink")
        self.db=sqlite3.connect(str(p),isolation_level=None,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS evidence(
            ordinal INTEGER PRIMARY KEY,nonce TEXT NOT NULL UNIQUE,
            predecessor TEXT NOT NULL,record BLOB NOT NULL,
            commitment TEXT NOT NULL UNIQUE)""")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    def audit(self,pinned_tip=None):
        prior=GENESIS
        rows=self.db.execute("SELECT ordinal,nonce,predecessor,record,commitment FROM evidence ORDER BY ordinal").fetchall()
        for ordinal,(idx,nonce,prev,body,commit) in enumerate(rows,1):
            if idx!=ordinal or prev!=prior or type(body)!=bytes:
                raise Hold("039 evidence ancestry discontinuity")
            try:parsed=json.loads(body)
            except (ValueError,UnicodeError) as e:raise Hold("039 invalid evidence JSON") from e
            if (type(parsed)!=dict or canonical(parsed)!=body or
                set(parsed)!={"domain","ordinal","nonce","predecessor","evidence"} or
                parsed["domain"]!=DOMAIN or parsed["ordinal"]!=ordinal or
                parsed["nonce"]!=nonce or parsed["predecessor"]!=prior):
                raise Hold("039 retained evidence substituted")
            ev=parsed["evidence"]
            if type(ev)!=dict or set(ev)!={"receipt_sha256","retrieval_a_sha256",
                     "retrieval_b_sha256","url_a","url_b","claimed_separate_origin_hosts",
                     "trust_domain_independence"}:
                raise Hold("039 retained evidence schema changed")
            for k in ("receipt_sha256","retrieval_a_sha256","retrieval_b_sha256"):
                pin(ev[k])
            if digest(body)!=commit:raise Hold("039 retained evidence commitment corrupt")
            prior=commit
        if pinned_tip is not None and pin(pinned_tip)!=prior:
            raise Hold("039 retained highwater mismatch")
        return {"count":len(rows),"tip":prior}
    def consume(self,verdict,nonce,expected_tip):
        pin(expected_tip)
        if type(nonce)!=str or NONCE.fullmatch(nonce) is None:
            raise Hold("039 invalid one-use nonce")
        if type(verdict)!=dict or verdict.get("status")!="PINNED_HTTPS_READBACK_MATCHED":
            raise Hold("039 remote verification missing")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            state=self.audit(expected_tip)
            if self.db.execute("SELECT 1 FROM evidence WHERE nonce=?",(nonce,)).fetchone():
                raise Hold("039 remote nonce replay")
            record={"domain":DOMAIN,"ordinal":state["count"]+1,"nonce":nonce,
                    "predecessor":state["tip"],"evidence":verdict["evidence"]}
            blob=canonical(record);commit=digest(blob)
            self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?)",(
                record["ordinal"],nonce,state["tip"],blob,commit))
            self.db.execute("COMMIT")
            return {"status":"RETRIEVAL_EVIDENCE_RETAINED","tip":commit,
                    "ordinal":record["ordinal"],"independent_custody":"HOLD"}
        except BaseException:
            if self.db.in_transaction:self.db.execute("ROLLBACK")
            raise

def main(args):
    # Live pinned remote *byte* check; no synthetic trust assertion.
    if len(args)!=6 or args[1]!="fetch":
        print("HOLD: remote039.py fetch URL EXPECTED_SHA256 ALLOWLIST_HOST OUTPUT_FILE",file=sys.stderr)
        return 2
    try:
        _,_,url,expected,host,out=args
        raw=fetch_pinned(url,expected,[host])
        p=Path(out)
        if p.exists() or p.is_symlink():raise Hold("039 output exists")
        p.write_bytes(raw)
        print(json.dumps({"status":"HTTPS_BYTES_MATCHED","sha256":digest(raw),
                          "bytes":len(raw),"independent_custody":"HOLD"},sort_keys=True))
        return 0
    except (Hold,OSError) as e:
        print("HOLD: "+str(e),file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main(sys.argv))
