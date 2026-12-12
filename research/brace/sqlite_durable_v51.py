#!/usr/bin/env python3
"""BRACE v51 local durable SQLite challenge consumption; NOT off-host custody."""
import hashlib,json,os,re,sqlite3,sys
HEX=re.compile(r'^[0-9a-f]{64}$')
DOMAIN='BRACE/LOCAL-DURABLE-CHALLENGE/v51'
def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(v):
    return hashlib.sha256(canonical(v).encode()).hexdigest()
def check(ok,why):
    if not ok: raise ValueError('{{ why? [[ d i d (( u stop )) ]] }}: '+why)
def verify(db):
    prev=None;seen=set();count=0
    for seq,previous,nonce,tip,record_hash in db.execute(
      'SELECT seq,previous,nonce,registry_tip,receipt_hash FROM receipts ORDER BY seq'):
        count+=1
        check(seq==count and previous==prev,'receipt chain predecessor mismatch')
        check(HEX.fullmatch(tip) is not None and nonce not in seen,'duplicate or malformed consumed challenge')
        body=dict(domain=DOMAIN,seq=seq,previous=previous,nonce=nonce,registryTip=tip)
        check(digest(body)==record_hash,'receipt content hash mismatch')
        prev=record_hash;seen.add(nonce)
    return count,prev
def open_existing(path):
    check(path.endswith('.sqlite') and os.path.isfile(path),'existing registry required')
    db=sqlite3.connect('file:'+os.path.abspath(path)+'?mode=rw',uri=True,timeout=5,isolation_level=None)
    db.execute('PRAGMA busy_timeout=5000')
    return db
def run(cmd,path,pin,nonce=None,registry_tip=None):
    check(pin is None or HEX.fullmatch(pin) is not None,'caller pin invalid')
    if cmd=='init':
        check(not os.path.exists(path),'refuse initialization over existing database')
        db=sqlite3.connect(path,timeout=5,isolation_level=None)
        try:
            db.execute('PRAGMA journal_mode=DELETE')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('CREATE TABLE receipts (seq INTEGER PRIMARY KEY,previous TEXT, nonce TEXT NOT NULL UNIQUE,registry_tip TEXT NOT NULL,receipt_hash TEXT NOT NULL UNIQUE)')
        finally: db.close()
        return dict(status='LOCAL_INITIALIZED_FINALITY_HOLD',count=0,tip=None,externalFinality='HOLD')
    check(cmd in ('consume','read'),'unknown operation')
    db=open_existing(path)
    try:
        if cmd=='consume':
            check(isinstance(nonce,str) and 24<=len(nonce)<=128,'invalid nonce')
            check(HEX.fullmatch(registry_tip or '') is not None,'missing highwater')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA journal_mode=DELETE')
            db.execute('BEGIN IMMEDIATE')
        else: db.execute('BEGIN')
        count,tip=verify(db)
        check(tip==pin,'caller-retained chain tip mismatch')
        if cmd=='read':
            db.execute('ROLLBACK')
            return dict(status='LOCAL_READBACK_FINALITY_HOLD',count=count,tip=tip,externalFinality='HOLD')
        body=dict(domain=DOMAIN,seq=count+1,previous=tip,nonce=nonce,registryTip=registry_tip)
        new_tip=digest(body)
        try:
            db.execute('INSERT INTO receipts (seq,previous,nonce,registry_tip,receipt_hash) VALUES (?,?,?,?,?)',
                       (count+1,tip,nonce,registry_tip,new_tip))
        except sqlite3.IntegrityError: raise ValueError('duplicate consumed challenge')
        db.execute('COMMIT')
    except Exception:
        if db.in_transaction: db.execute('ROLLBACK')
        raise
    finally: db.close()
    again=open_existing(path)
    try:
        n,observed=verify(again)
        check(n==count+1 and observed==new_tip,'post-commit readback mismatch')
    finally: again.close()
    return dict(status='LOCAL_DURABLE_CONSUMPTION_FINALITY_HOLD',count=count+1,tip=new_tip,externalFinality='HOLD')
if __name__=='__main__':
    try:
        check(len(sys.argv)==3,'usage: worker command path; JSON request on stdin')
        req=json.load(sys.stdin)
        check(type(req)==dict and set(req)<= {'pin','nonce','registryTip'},'unexpected request fields')
        print(canonical(run(sys.argv[1],sys.argv[2],req.get('pin'),req.get('nonce'),req.get('registryTip'))))
    except Exception as e:
        print(str(e),file=sys.stderr);sys.exit(1)
