#!/usr/bin/env python3
"""BRACE v55: two-stage local backup/restore ceremony. NOT physical cold restart."""
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
WORKER=Path(__file__).with_name('sqlite_durable_v51.py')
def canon(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def hold(msg): raise ValueError('{{ why? [[ d i d (( u stop )) ]] }}: '+msg)
def require(ok,msg):
    if not ok: hold(msg)
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        while True:
            chunk=f.read(65536)
            if not chunk: break
            h.update(chunk)
    return h.hexdigest()
def worker(op,path,pin,nonce=None,registry_tip=None):
    payload={'pin':pin}
    if nonce is not None: payload['nonce']=nonce
    if registry_tip is not None: payload['registryTip']=registry_tip
    p=subprocess.run([sys.executable,str(WORKER),op,path],input=canon(payload),
                     text=True,capture_output=True,timeout=15)
    return p
def read(path,tip,count):
    p=worker('read',path,tip)
    require(p.returncode==0,'read-only trusted-tip readback failed')
    try: result=json.loads(p.stdout)
    except Exception: hold('invalid worker readback')
    require(result.get('tip')==tip and result.get('count')==count and
       result.get('externalFinality')=='HOLD','readback count or pin mismatch')
    return result
def valid(req,fields):
    require(type(req)==dict and set(req)==set(fields),'unexpected ceremony fields')
def paths_unique(*paths):
    resolved=[str(Path(p).resolve()) for p in paths]
    require(len(set(resolved))==len(resolved),'source, backup and restore must differ')
def copy_exclusive(src,dst):
    require(Path(src).is_file() and not Path(dst).exists(),'source missing or destination exists')
    with open(src,'rb') as source,open(dst,'xb') as target:
        shutil.copyfileobj(source,target)
        target.flush();os.fsync(target.fileno())
def backup(q):
    valid(q,['source','backup','tip','count'])
    src,dst=q['source'],q['backup'];paths_unique(src,dst)
    read(src,q['tip'],q['count'])
    before=sha(src);copy_exclusive(src,dst)
    require(sha(src)==before and sha(dst)==before,'backup snapshot changed')
    return {'status':'LOCAL_BACKUP_SNAPSHOT_FINALITY_HOLD',
            'backupSha256':before,'trustedTip':q['tip'],'count':q['count'],
            'physicalPowerCycleProven':False,'externalFinality':'HOLD'}
def restore(q):
    valid(q,['backup','restored','backupSha256','tip','count',
              'consumedNonce','registryTip'])
    b,d=q['backup'],q['restored'];paths_unique(b,d)
    require(type(q['backupSha256'])==str and len(q['backupSha256'])==64 and
       sha(b)==q['backupSha256'],'backup SHA mismatch')
    require(type(q['consumedNonce'])==str and 24<=len(q['consumedNonce'])<=128,
       'missing consumed challenge')
    copy_exclusive(b,d)
    require(sha(d)==q['backupSha256'],'restored SHA mismatch')
    read(d,q['tip'],q['count'])
    replay=worker('consume',d,q['tip'],q['consumedNonce'],q['registryTip'])
    require(replay.returncode!=0 and 'duplicate' in replay.stderr,
       'replay was not explicitly rejected')
    read(d,q['tip'],q['count'])
    require(sha(d)==q['backupSha256'],'rejected replay changed recovery bytes')
    return {'status':'LOCAL_RESTORED_READBACK_REPLAY_REJECTED_FINALITY_HOLD',
            'restoredSha256':sha(d),'trustedTip':q['tip'],'count':q['count'],
            'replayRejected':True,'sameHostSimulation':True,
            'independentCustodyProven':False,
            'physicalPowerCycleProven':False,'externalFinality':'HOLD'}
if __name__=='__main__':
    try:
        require(len(sys.argv)==2 and sys.argv[1] in ('backup','restore'),'invalid ceremony mode')
        q=json.load(sys.stdin)
        print(canon(backup(q) if sys.argv[1]=='backup' else restore(q)))
    except Exception as ex:
        print(str(ex),file=sys.stderr);sys.exit(1)
