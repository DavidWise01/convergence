"""BITNET-004. Python 3.12 and NumPy 2.3.5. Run python bitnet-004.py names.txt > result.json
Input https://github.com/karpathy/makemore/blob/8f79bd0126eaef5eb82d346c9f85ae20ea1c476a/names.txt
No network. The measurements of elapsed time vary by machine and load.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import itertools, json, hashlib, sys, time, platform, statistics
from pathlib import Path
import numpy as np

HASH='0a30b5557f192f32ab962680889aac5f6fda0f4cecf40a6d0b5694f58ea8cc4d'
MODES=['sd','sdq','raw','rawq','rotated','newest','count']
ABC='.abcdefghijklmnopqrstuvwxyz'
RUNS=5
WIDTH=64
STEPS=120
N_BOOT=2000

def require(ok):
    if not ok: raise ValueError('failed audit invariant')

def make_data(path):
    raw=Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==HASH)
    lines=raw.decode('ascii').splitlines()
    names=sorted(set(lines))
    require(len(names)==29494 and all(len(n)>0 and all(c in ABC[1:] for c in n) for n in names))
    np.random.default_rng(400).shuffle(names)
    def text_rows(group):
        # Start at a boundary and predict each character, including the end marker.
        for name in group:
            v=[0,0,0]+[ABC.index(x) for x in name]+[0]
            yield [v[t-3:t+1] for t in range(3,len(v))]
    split=(names[:23595],names[23595:26544],names[26544:])
    require(sum(map(len,split))==len(set().union(*split)))
    def generated(n,seed):
        # Positive control. The preceding three trits label the next noisy trit.
        rng=np.random.default_rng(seed)
        for _ in range(n):
            v=rng.integers(3,size=3).tolist()
            for j in range(48):
                l,c,r=v[-3:]
                z=2 if l==c==r==1 else 0 if c==1 and l!=1 and r!=1 else 1
                v.append(int(rng.integers(3)) if rng.random()<.30 else z)
            yield [v[j-3:j+1] for j in range(3,len(v))]
    def pack(seq):
        x=list(seq)
        return np.asarray(list(itertools.chain.from_iterable(x)),dtype=np.int32),np.asarray(list(map(len,x)))
    return {'names':[pack(text_rows(g)) for g in split],
            'planted':[pack(generated(n,seed)) for n,seed in [(2000,401),(250,402),(250,403)]]}

def alphabet(n,run):
    if n==3: return np.arange(-1,2,dtype=np.float32)[:,None]
    a=np.array(list(itertools.product((-1,0,1),repeat=3)),dtype=np.float32)
    if run: np.random.default_rng(680+run).shuffle(a)
    return a

def features(context,codes,mode):
    tri=codes[context]
    a,b,c=tri[:,0],tri[:,1],tri[:,2]
    s=a+b+c
    d=a-c
    if mode=='sd': return np.concatenate((s/3,d/2),axis=1)
    if mode=='sdq': return np.concatenate((s/3,d/2,(s*s+d*d)/9),axis=1)
    raw=tri.reshape(len(tri),-1)
    if mode=='raw': return raw
    if mode=='rotated': d=b-c  # leaves oldest out of the difference
    if mode=='newest': d=a-b   # leaves newest out of the difference
    if mode=='count': return np.concatenate((raw,(a*a+b*b+c*c)/3),axis=1)
    return np.concatenate((raw,(s*s+d*d)/9),axis=1)

def aggregate(a,n):
    ids=a[:,0]*n*n+a[:,1]*n+a[:,2]
    unique,inv=np.unique(ids,return_inverse=True)
    counts=np.zeros((len(unique),n),dtype=np.float32)
    np.add.at(counts,(inv,a[:,3]),1)
    ctx=np.stack([unique//(n*n),unique//n%n,unique%n],axis=1)
    return ctx,counts,inv

def forward(x,net):
    w,b,v,d=net
    h=np.tanh((x@w)/3+b)
    z=(h@v)/4+d
    z-=z.max(axis=1,keepdims=True)
    e=np.exp(z)
    return h,e/e.sum(axis=1,keepdims=True)

def train(dataset,mode,codes,run):
    n=len(codes)
    (a,counts,_),(b,val,_),_=dataset
    x,y=features(a,codes,mode),features(b,codes,mode)
    freq=counts.sum(axis=1,keepdims=True)
    rng=np.random.default_rng(800+run)
    # A shared prefix of the same initial input matrix and identical output weights within each run.
    w=rng.uniform(-.78,.78,(12,WIDTH)).astype('f')[:x.shape[1]].copy()
    v=rng.uniform(-.78,.78,(WIDTH,n)).astype('f')
    pars=[w,np.zeros(WIDTH,'f'),v,np.zeros(n,'f')]
    first=[np.zeros_like(p) for p in pars]
    second=[np.zeros_like(p) for p in pars]
    best=float('inf')
    for step in range(1,STEPS+1):
        # Warmup uses continuous shadow matrices. Straight-through gradients then update ternary weights.
        net=[np.rint(p) if step>30 and i%2==0 else p for i,p in enumerate(pars)]
        h,p=forward(x,net)
        dz=(p*freq-counts)/counts.sum()
        dh=(dz@net[2].T)*(1-h*h)/4
        grads=[x.T@dh/3,dh.sum(axis=0),h.T@dz/4,dz.sum(axis=0)]
        alpha=.055 if step<=30 else .018 if step<=90 else .004
        for i,(par,g) in enumerate(zip(pars,grads)):
            first[i]=.9*first[i]+.1*g
            second[i]=.999*second[i]+.001*g*g
            par-=alpha*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1e-8)
            if i%2==0:np.clip(par,-1,1,out=par)
        if step>=30 and step%3==0:
            model=[np.rint(p) if i%2==0 else p.copy() for i,p in enumerate(pars)]
            prob=forward(y,model)[1]
            loss=float(-(val*np.log(prob)).sum(dtype=np.float64)/val.sum())
            if loss<best:
                best,best_step,saved=loss,step,model
    require(all(np.isin(p,[-1,0,1]).all() for p in saved[::2]))
    return saved,best,best_step

def predict(context,mode,codes,net):
    return forward(features(context,codes,mode),net)[1]

def evaluate(test,agg,mode,codes,net):
    a,lengths=test
    ctx,_,inv=agg
    prob=predict(ctx,mode,codes,net)[inv]
    require(np.allclose(prob.sum(axis=1),1,atol=1e-5))
    losses=-np.log(prob[np.arange(len(a)),a[:,3]].astype(float))
    hits=(prob.argmax(axis=1)==a[:,3])
    starts=np.cumsum(lengths)-lengths
    return np.stack([np.add.reduceat(losses,starts),np.add.reduceat(hits,starts)],axis=1)

def interval(d,lengths):
    # Resample entire held-out sequences after averaging paired differences across training runs.
    rng=np.random.default_rng(901)
    samples=[]
    for i in range(0,N_BOOT,100):
        ids=rng.integers(len(d),size=(100,len(d)))
        samples.extend(d[ids].sum(axis=1)/lengths[ids].sum(axis=1)[:,None])
    return np.quantile(samples,[.025,.975],axis=0).T.tolist()

def bench(a,codes,nets):
    # Warmed single-thread batched probabilities including encoding. No train or file I/O.
    x=a[:4096,:3].copy()
    rng=np.random.default_rng(970)
    ts={m:[] for m in MODES}
    for j in range(18):
        for m in rng.permutation(MODES):
            begin=time.perf_counter_ns()
            for k in range(5):
                predict(x,m,codes,nets[m])
            t=(time.perf_counter_ns()-begin)/(5*len(x))
            if j>=3:ts[m].append(round(t,2))
    return ts

def backoff(train,test,n):
    # Interpolate most-specific counts with successively shorter suffixes.
    p=np.full((len(test),n),1/n,dtype=float)
    for depth in range(4):
        mul=n**np.arange(depth)
        def key(x): return x[:,3-depth:3]@mul
        tab=np.zeros((n**depth,n))
        np.add.at(tab,(key(train),train[:,3]),1)
        t=tab[key(test)]
        p=(t+10*p)/(t.sum(axis=1,keepdims=True)+10)
    loss=-np.log(p[np.arange(len(test)),test[:,3]]).mean()
    return dict(accuracy=float(np.mean(p.argmax(axis=1)==test[:,3])),loss=float(loss),
                perplexity=float(np.exp(loss)))

def main(path):
    data=make_data(path)
    out={'numpy':np.__version__,'python':platform.python_version(),'machine':platform.machine(),'datasets':{}}
    for name,parts in data.items():
        n=27 if name=='names' else 3
        ag=[aggregate(a,n) for a,_ in parts]
        a,lengths=parts[2]
        result={'split_sequences':[len(l) for _,l in parts], 'split_tokens':[len(x) for x,_ in parts],
                'distinct_contexts':[len(c) for c,_,_ in ag], 'runs':[], 'summary':{}, 'comparisons':{}}
        result['count_baseline']=backoff(parts[0][0],a,n)
        out['datasets'][name]=result
        collected={m:[] for m in MODES}
        for run in range(RUNS):
            codes=alphabet(n,run)
            row={}
            result['runs'].append(row)
            nets={}
            for m in MODES:
                tic=time.perf_counter()
                net,best,epoch=train(ag,m,codes,run)
                elapsed=time.perf_counter()-tic
                nets[m]=net
                scores=evaluate(parts[2],ag[2],m,codes,net)
                collected[m].append(scores)
                loss,acc=scores.sum(axis=0)/len(a)
                row[m]=dict(accuracy=float(acc),loss=float(loss),validation=best,step=epoch,training_s=round(elapsed,5))
            if run==0:
                result['first_weights']={m:[v.astype(int).tolist() if i%2==0 else v.tolist() for i,v in enumerate(net)] for m,net in nets.items()}
                result['ns_per_token']=bench(a,codes,nets)
        for mode in MODES:
            rr=[r[mode] for r in result['runs']]
            loss,acc=np.mean(collected[mode],axis=0).sum(axis=0)/len(a)
            info=dict(loss=float(loss),accuracy=float(acc),perplexity=float(np.exp(loss)),
                      median_train_s=statistics.median(r['training_s'] for r in rr),
                      median_ns=statistics.median(result['ns_per_token'][mode]),
                      matrix_entries=sum(v.size for v in nets[mode][::2]))
            result['summary'][mode]=info
        for base,changed in [('sd','sdq'),('raw','rawq'),('rotated','rawq'),('sdq','rawq'),('newest','rawq'),('count','rawq')]:
            diffs=np.array(collected[changed])-np.array(collected[base])
            delta=diffs.mean(axis=0)
            result['comparisons'][changed+'-'+base]=dict(delta=(delta.sum(axis=0)/len(a)).tolist(),
                         sequence_bootstrap=interval(delta,lengths),
                         paired_deltas=(diffs.sum(axis=1)/len(a)).tolist())
    return out

if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),separators=(',',':'),allow_nan=False))
