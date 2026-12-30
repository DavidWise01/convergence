"""BITNET-010. Run python3 bitnet-010.py [new_weights_dir] > results.json.
Keep audits 004–009 together. Primary: two-pass ordered recall with the
previous reading absent in either slot vs a size/class matched previous-only split.
"""
from pathlib import Path
import runpy,sys,json,platform
from concurrent.futures import ProcessPoolExecutor
nine=runpy.run_path(str(Path(__file__).with_name('bitnet-009.py')))
import numpy as np
lab,check,K,X,Y,MODES=[nine[k] for k in ['lab','check','K','X','Y','MODES']]
MATS=nine['features']()
R=[nine['reading'](x) for x in X]
PROTOCOLS=['previous','previous_control','current','current_control','joint','joint_control']
N=5

def partition(kind,seed):
    if kind!='joint':return nine['partition'](kind,seed)
    rng=np.random.default_rng(11000+seed)
    ids=np.empty(81,int)
    for y in range(3):ids[rng.permutation(np.where(Y==y)[0])]=np.arange(27)
    return ids

def sample(pool,counts,rng):
    return np.sort(np.concatenate([rng.choice(pool[Y[pool]==y],n,replace=False)
                                   for y,n in enumerate(counts)]))

def split(key,seed,f):
    kind=key.split('_')[0]
    control=key!=kind
    folds=partition(kind,seed)
    test=np.where(folds==f)[0]
    rng=np.random.default_rng(21000+100*seed+f)
    slots={'previous':[0],'current':[1],'joint':[0,1]}[kind]
    bans=[set(R[i][j] for i in test) if j in slots else set() for j in (0,1)]
    union=bans[0]|bans[1]
    strict=np.array([i for i in range(81) if union.isdisjoint(R[i])])
    same=np.array([i for i in range(81) if all(R[i][j] not in bans[j] for j in slots)])
    check(set(strict)<=set(same) and set(same).isdisjoint(test))
    if kind=='joint':
        # Share the exact validation set so checkpoint selection never sees a held reading.
        val=sample(strict,[3,3,3],rng)
        train=np.setdiff1d(strict,val)
        pool=np.setdiff1d(same,val)
    else:
        # Preserve 009 folds. Use identical validation sets in each pair.
        tr,va,te=nine['split'](folds,f)
        check(np.array_equal(test,te) and len(same)==72)
        train=np.intersect1d(tr,strict)
        val=np.intersect1d(va,strict)
        pool=tr
    counts=np.bincount(Y[train],minlength=3)
    check(counts.min()>0 and set(Y[val])=={0,1,2})
    if control:train=sample(pool,counts,rng)
    check(len(set(train)|set(val)|set(test))==len(train)+len(val)+len(test))
    return train,val,test

def one(job):
    key,seed,fold,directory=job
    train,val,test=split(key,seed,fold)
    ti,ty=nine['noisy'](train)
    vi,vy=nine['noisy'](val)
    init=1000+seed*9+fold if not key.startswith('joint') else 3000+seed*27+fold
    row=dict(train=train.tolist(),validation_ids=val.tolist(),test=test.tolist(),fit_seed=init)
    for m,full in MATS.items():
        mu=full[train].mean(axis=0,dtype=float).astype('f')
        sd=np.maximum(full[train].std(axis=0,dtype=float).astype('f'),.01)
        x=(full-mu)/sd
        net,best,epoch=lab['fit'](x[ti],ty,x[vi],vy,3,init)
        if directory:np.savez(Path(directory)/f'{key}-{seed}-{fold}-{m}.npz',mu,sd,*net)
        pred=[];loss=[];seen=[]
        for k in K:
            p=lab['forward'](x,net,k)[0]
            check(np.isfinite(p).all() and np.allclose(p.sum(1),1))
            pred.append(''.join(str(v) for v in p[test].argmax(1)))
            loss.append(float(-np.log(p[test,Y[test]].astype(float)).mean()))
            seen.append(int((p[train].argmax(1)==Y[train]).sum()))
        row[m]=dict(checkpoint=epoch,validation=best,predictions=pred,test_loss=loss,train_hits=seen)
    print(key,seed,fold,file=sys.stderr,flush=True)
    return row

def report(key,rows):
    kind=key.split('_')[0]
    assignment=[partition(kind,i).tolist() for i in range(N)]
    nf=len(rows)//N
    summary={}
    for m in MODES:
        hits=np.full((N,len(K),81),-1,int)
        train=[];loss=[]
        for i,r in enumerate(rows):
            ids=r['test']
            pred=np.array([list(map(int,row)) for row in r[m]['predictions']])
            hits[i//nf][:,ids]=pred==Y[ids]
            train.append(np.array(r[m]['train_hits'])/len(r['train']))
            loss.append(r[m]['test_loss'])
        check(hits.min()>=0)
        summary[m]=dict(correct=hits.sum(axis=(0,2)).tolist(),by_repeat=hits.sum(axis=2).tolist(),
             pattern_hits=hits.sum(axis=0).tolist(),train_accuracy=np.mean(train,axis=0).tolist(),
             test_loss=np.mean(loss,axis=0).tolist(),
             unanimous_correct=hits.all(axis=0).sum(axis=1).tolist(),never_correct=(~hits.any(axis=0)).sum(axis=1).tolist())
    return dict(folds=nf,assignment=assignment,summary=summary,rows=rows)

if __name__=='__main__':
    directory=sys.argv[1] if len(sys.argv)>1 else None
    if directory:Path(directory).mkdir(exist_ok=False)
    jobs=[(key,s,f,directory) for key in PROTOCOLS for s in range(N)
          for f in range(27 if key.startswith('joint') else 9)]
    for job in jobs:split(*job[:3])
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(one,jobs,chunksize=1))
    out=dict(id='BITNET-010',numpy=np.__version__,python=platform.python_version(),
        primary='two-pass ordered oldest-trit accuracy, previous vs previous_control',
        loops=K,models=len(jobs)*len(MODES),repeats=N,patterns=X.tolist(),
        protocols={key:report(key,[r for job,r in zip(jobs,rows) if job[0]==key]) for key in PROTOCOLS})
    print(json.dumps(out,separators=(',',':'),allow_nan=False))
