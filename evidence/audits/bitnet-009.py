"""BITNET-009. Run python3 bitnet-009.py > results.json next to audits 004 through 008.
Optional: pass a fresh directory as argument to save every fit for independent replay.
Primary: out-of-fold clean oldest-trit accuracy of ordered witnesses at depth 2.
"""
from pathlib import Path
import sys,runpy,itertools,json,platform
from concurrent.futures import ProcessPoolExecutor
lab=runpy.run_path(str(Path(__file__).with_name('bitnet-008.py')))
import numpy as np
check,K,W=lab['check'],lab['K'],lab['seven']['witness']
T=(-1,0,1)
X=np.array(list(itertools.product(T,repeat=4)),int)
Y=X[:,0]+1
TRIPLES=list(itertools.product(T,repeat=3))
PROTOCOLS=['patterns','previous','current','both','matched']
SEEDS=5
MODES=['ordered','signed','direct']
def reading(x):
    return [W(x[:3]),W(x[1:])]
def features():
    w=np.array([reading(x) for x in X],dtype='f').reshape(-1,8)/9
    sd=np.array([[a+b+c,a-c,b+c+d,b-d] for a,b,c,d in X],dtype='f')
    # Two 4-column views. Signed sums/differences with magnitudes carry the same information.
    z=np.column_stack((sd[:,:2],abs(sd[:,:2]),sd[:,2:],abs(sd[:,2:])))
    mats={'ordered':w,'signed':z,'direct':np.hstack((X,abs(X))).astype('f')}
    for x in mats.values():check(len(np.unique(x,axis=0))==81)
    for i,x in enumerate(X):check(lab['seven']['decode'](*reading(x))==tuple(x))
    return mats

def partition(kind,seed):
    rng=np.random.default_rng(9081+seed)
    if kind in ('patterns','both','matched'):
        folds=np.empty(81,int)
        for i in range(3):
            folds[rng.permutation(np.flatnonzero(Y==i))]=np.repeat(np.arange(9),3)
    else:
        # Each witness bucket has at most two triples. Keep collisions together.
        buckets={}
        for t in TRIPLES:buckets.setdefault(W(t),[]).append(t)
        groups=[list(g) for g in buckets.values() if len(g)==2]+[[] for _ in range(5)]
        for a in T:
            pool=[g[0] for g in buckets.values() if len(g)==1 and g[0][0]==a]
            rng.shuffle(pool)
            for group in groups:
                if all(t[0]!=a for t in group):group.append(pool.pop())
            check(not pool)
        ids=rng.permutation(9)
        fmap={W(t):ids[i] for i,g in enumerate(groups) for t in g}
        column=0 if kind=='previous' else 1
        folds=np.array([fmap[reading(x)[column]] for x in X])
        check(all(len(set(folds[[reading(x)[column]==w for x in X]]))==1 for w in buckets))
    for f in range(9):
        check(np.array_equal(np.bincount(Y[folds==f]),[3,3,3]))
    return folds

def split(folds,f):
    return [np.flatnonzero(m) for m in [((folds!=f)&(folds!=(f+1)%9)),folds==(f+1)%9,folds==f]]
def purged(kind,folds,seed,f):
    # Exploratory follow-up. Hold out the same test cases as in patterns.
    tr,va,te=split(folds,f)
    if kind not in ('both','matched'):return tr,va,te
    rng=np.random.default_rng(14000+9*seed+f)
    excluded=[{reading(X[i])[j] for i in te} for j in range(2)]
    def keep(ids):
        allowed=np.array([i for i in ids if all(w not in excluded[j] for j,w in enumerate(reading(X[i])))],int)
        check(len(allowed)>0)
        if kind=='both':return allowed
        # Subsample the original pools, matching exact label counts after purging.
        return np.sort(np.concatenate([rng.choice(ids[Y[ids]==label],int(np.sum(Y[allowed]==label)),replace=False)
                                       for label in range(3)]))
    return keep(tr),keep(va),te

def noisy(ids):
    # BITNET-008 generator in expectation. 80% copy + 20% uniform gives 13:1:1.
    y=Y[ids]
    labels=np.stack([y]*13+[(y+1)%3,(y+2)%3],axis=1).flatten()
    return np.repeat(ids,15),labels

def one(job):
    kind,seed,fold,directory=job
    folds=partition(kind,seed)
    train,val,test=purged(kind,folds,seed,fold)
    ti,ty=noisy(train)
    vi,vy=noisy(val)
    check(len(set(ti)|set(vi)|set(test))==len(train)+len(val)+9 and len(test)==9)
    row={'train':train.tolist(),'validation_ids':val.tolist(),'test':test.tolist()}
    for m,full in features().items():
        mu=full[train].mean(axis=0,dtype=float).astype('f')
        sd=full[train].std(axis=0,dtype=float).astype('f')
        sd=np.maximum(sd,.01)
        x=(full-mu)/sd
        check(len(np.unique(x,axis=0))==81)
        net,best,epoch=lab['fit'](x[ti],ty,x[vi],vy,3,1000+seed*9+fold)
        if directory:np.savez(Path(directory)/f'{kind}-{seed}-{fold}-{m}.npz',mu,sd,*net)
        pred=[];loss=[];seen=[]
        for k in K:
            p=lab['forward'](x,net,k)[0]
            check(np.isfinite(p).all() and np.allclose(p.sum(1),1))
            pred.append(''.join(str(v) for v in p[test].argmax(1)))
            loss.append(float(-np.log(p[test,Y[test]].astype(float)).mean()))
            seen.append(int((p[train].argmax(1)==Y[train]).sum()))
        row[m]=dict(checkpoint=epoch,validation=best,predictions=pred,test_loss=loss,train_hits=seen)
    print(kind,seed,fold,file=sys.stderr,flush=True)
    return row

def report(kind,all_rows):
    assignment=[partition(kind,i).tolist() for i in range(SEEDS)]
    summary={}
    for m in MODES:
        grids=np.full((SEEDS,len(K),81),-1,int)
        fits=[];train=[];loss=[]
        for seed,folds in enumerate(assignment):
            for f in range(9):
                r=all_rows[seed*9+f][m]
                ids=np.flatnonzero(np.array(folds)==f)
                pred=np.array([list(map(int,row)) for row in r['predictions']])
                grids[seed][:,ids]=pred
                fits.append((pred==Y[ids]).sum(axis=1))
                train.append(np.array(r['train_hits'])/len(all_rows[seed*9+f]['train']))
                loss.append(r['test_loss'])
        check(grids.min()>=0)
        hits=grids==Y
        check(np.array_equal(hits.sum(axis=(0,2)),np.sum(fits,axis=0)))
        summary[m]=dict(correct=hits.sum(axis=(0,2)).tolist(),by_repeat=hits.sum(axis=2).tolist(),
             pattern_hits=hits.sum(axis=0).tolist(),train_accuracy=np.mean(train,axis=0).tolist(),
             test_loss=np.mean(loss,axis=0).tolist(),
             unanimous_correct=hits.all(axis=0).sum(axis=1).tolist(),never_correct=(~hits.any(axis=0)).sum(axis=1).tolist())
    return dict(assignment=assignment,summary=summary,rows=all_rows)

if __name__=='__main__':
    directory=sys.argv[1] if len(sys.argv)>1 else None
    if directory:Path(directory).mkdir(exist_ok=False)
    jobs=[(kind,s,f,directory) for kind in PROTOCOLS for s in range(SEEDS) for f in range(9)]
    with ProcessPoolExecutor(max_workers=6) as pool:
        observations=list(pool.map(one,jobs,chunksize=1))
    out=dict(id='BITNET-009',numpy=np.__version__,python=platform.python_version(),
        primary='ordered at 2 loops on pattern holdout, clean oldest-trit accuracy',
        loops=K,models=len(jobs)*len(MODES),repeats=SEEDS,patterns=X.tolist(),
        protocols={kind:report(kind,observations[i*45:(i+1)*45]) for i,kind in enumerate(PROTOCOLS)})
    print(json.dumps(out,separators=(',',':'),allow_nan=False))
