"""BITNET-008. python3 bitnet-008.py names.txt > results.json
Keep BITNET-004 through 007 Python audits in the same directory. NumPy only.
Primary: delayed-copy accuracy gain from 1 to 4 loops, ordered vs average (paired interaction).
"""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import runpy,sys,json,itertools,platform
from concurrent.futures import ProcessPoolExecutor
import numpy as np
root=Path(__file__).parent
six=runpy.run_path(str(root/'bitnet-006.py'))
seven=runpy.run_path(str(root/'bitnet-007.py'))
old=six['old']
check=old['require']
K=[1,2,3,4,5,8,13]
MODES=['ordered','average','direct','current']
RUNS=5
WIDTH=48
STEPS=560
BATCH=256
def data(path):
    return dict(copy=[six['prev']['delayed'](n,s) for n,s in [(2000,810),(250,811),(250,812)]],
                letters=six['data'](path)['letters'])

def encode(part,codes):
    a,lengths=part
    start=np.cumsum(lengths)-lengths
    tri=codes[a[:,:3]]
    _,pairs=six['channels'](*tri.transpose(1,0,2))
    w=np.hstack([pairs['dual'],pairs['mirror']])
    prev=np.roll(w,1,axis=0)
    prev[start]=0
    avg=np.zeros_like(w)
    for j in range(1,int(lengths.max())):
        ix=start[lengths>j]+j
        avg[ix]=.5*(avg[ix-1]+w[ix-1])
    older=np.roll(tri[:,0],1,axis=0)
    older[start]=0
    raw=np.hstack((older,tri.reshape(len(a),-1)))
    check(not prev[start].any() and not avg[start].any())
    return dict(ordered=np.hstack((prev,w)),average=np.hstack((avg,w)),
                direct=np.hstack((raw,abs(raw))),current=np.hstack((w,w))),a[:,3]-int(len(codes)==27)

def forward(x,net,k):
    w,r,v,b,g,t,d=net
    u=x@w/np.sqrt(np.float32(len(w)))+b
    h=np.zeros_like(u)
    tape=[]
    for i in range(k):
        y=np.tanh(u+(h@r)/7)
        gate=1/(1+np.exp(-(g+t*h)))
        tape.append((h,y,gate))
        h=h+gate*(y-h)
    z=(h@v)/5+d
    e=np.exp(z-z.max(axis=1,keepdims=True))
    return e/e.sum(axis=1,keepdims=True),(tape,h)

def gradients(x,y,net,k):
    w,r,v,b,g,t,d=net
    p,(tape,h)=forward(x,net,k)
    p[np.arange(len(y)),y]-=1
    p/=len(y)
    dv=h.T@p/5
    dh=p@v.T/5
    dr=np.zeros_like(r)
    du=np.zeros_like(h)
    dg=np.zeros_like(g)
    dt=np.zeros_like(t)
    for last,proposed,gate in reversed(tape):
        a=dh*(proposed-last)*gate*(1-gate)
        z=dh*gate*(1-proposed**2)
        dg+=a.sum(axis=0)
        dt+=(a*last).sum(axis=0)
        du+=z
        dr+=last.T@z/7
        dh=dh*(1-gate)+a*t+z@r.T/7
    return [x.T@du/np.sqrt(np.float32(len(w))),dr,dv,du.sum(axis=0),dg,dt,p.sum(axis=0)]

def init(rng,f,n):
    def mat(i,j):return rng.uniform(-.78,.78,(i,j)).astype('f')
    return [mat(f,WIDTH),mat(WIDTH,WIDTH),mat(WIDTH,n),np.zeros(WIDTH,'f'),
            np.full(WIDTH,.5,'f'),np.zeros(WIDTH,'f'),np.zeros(n,'f')]

def metrics(x,y,net):
    out=[]
    for k in K:
        p,_=forward(x,net,k)
        check(np.allclose(p.sum(axis=1),1,atol=1e-5))
        out.append(np.column_stack((-np.log(p[np.arange(len(y)),y].astype(float)),p.argmax(axis=1)==y)))
    return np.stack(out,axis=1)

def quant(params):
    return [np.rint(a) if i<3 else a.copy() for i,a in enumerate(params)]

def fit(x,y,val,vy,n,seed):
    rng=np.random.default_rng(8000+seed)
    pars=init(rng,x.shape[1],n)
    first=[np.zeros_like(a) for a in pars]
    second=[np.zeros_like(a) for a in pars]
    best=float('inf')
    # Each depth trained exactly once every seven batches. Same plan for all encodings.
    for step in range(1,STEPS+1):
        if (step-1)%7==0:schedule=rng.permutation(K)
        depth=int(schedule[(step-1)%7])
        ix=rng.integers(len(x),size=BATCH)
        gradients_now=gradients(x[ix],y[ix],pars if step<=140 else quant(pars),depth)
        lr=.023 if step<=140 else .006 if step<=420 else .001
        for i,(par,grad) in enumerate(zip(pars,gradients_now)):
            first[i]=.9*first[i]+.1*grad
            second[i]=.999*second[i]+.001*grad*grad
            par-=lr*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1e-8)
            np.clip(par,-1 if i<3 else -4,1 if i<3 else 4,out=par)
        if step>=140 and step%105==35:
            net=quant(pars)
            loss=float(metrics(val,vy,net)[:,:,0].mean())
            if loss<best:best,saved,epoch=loss,net,step
    check(all(np.isin(a,[-1,0,1]).all() for a in saved[:3]))
    return saved,best,epoch

def clean_probe():
    # All 81 four-trit contexts. Predict the oldest trit before label noise.
    rows=[]
    for x in itertools.product(range(3),repeat=4):
        rows.extend([x,(*x[1:],x[0])])
    f,_=encode((np.array(rows),np.full(81,2)),old['alphabet'](3,0))
    return {m:x[1::2] for m,x in f.items()},np.repeat(np.arange(3),27)

def carrier():
    # Exploratory PULSE follow-up. Match both endpoints, weight and transitions.
    bits='111011010000'
    strings=[''.join(s) for s in itertools.product('01',repeat=12)
             if s[0]=='1' and s[-1]=='0' and s.count('1')==6 and sum(a!=b for a,b in zip(s,s[1:]))==5]
    check(len(strings)==100 and bits in strings)
    strings.remove(bits)
    strings.insert(0,bits)
    # Literal trits 0 and +1 correspond to class IDs 1 and 2.
    v=np.array([[1+int(c) for c in word] for word in strings])
    windows=np.lib.stride_tricks.sliding_window_view(v,4,axis=1).copy()
    # A dummy target on the last window permits querying all 9 positions.
    rows=np.concatenate((windows,np.column_stack((v[:,-3:],v[:,0]))[:,None,:]),axis=1)
    feat,_=encode((rows.reshape(-1,4),np.full(100,10)),old['alphabet'](3,0))
    return {m:x.reshape(100,10,-1)[:,1:].reshape(900,-1) for m,x in feat.items()},v[:,:9].reshape(-1)

def run_one(args):
    name,seed,parts=args
    n=3 if name=='copy' else 26
    codes=old['alphabet'](3 if n==3 else 27,seed)
    (a,y),(b,vy),(c,ty)=[encode(part,codes) for part in parts]
    length=parts[2][1]
    starts=np.cumsum(length)-length
    rows,groups,weights={},{},{}
    for m in MODES:
        mean=a[m].mean(axis=0,dtype=float).astype('f')
        std=np.maximum(a[m].std(axis=0,dtype=float).astype('f'),.01)
        scale=lambda x:(x-mean)/std
        net,best,epoch=fit(scale(a[m]),y,scale(b[m]),vy,n,seed)
        test=metrics(scale(c[m]),ty,net)
        groups[m]=np.add.reduceat(test,starts,axis=0)
        rows[m]=dict(step=epoch,validation_mean=best,metrics=test.mean(axis=0).tolist())
        if n==3:
            mask=np.ones(len(ty),dtype=bool)
            mask[starts]=False
            rows[m]['after_start']=test[mask].mean(axis=0).tolist()
            pulse,labels=carrier()
            pm=metrics(scale(pulse[m]),labels,net).reshape(100,9,len(K),2)
            rows[m]['carrier']=pm[0].mean(axis=0).tolist()
            rows[m]['controls']=pm[1:].mean(axis=(0,1)).tolist()
            probe,target=clean_probe()
            rows[m]['clean_hits_81']=metrics(scale(probe[m]),target,net)[:,:,1].sum(axis=0).astype(int).tolist()
        if m=='ordered':
            # Intervention only. Exchange stored and current witnesses without retraining.
            switched=np.hstack(np.hsplit(c[m],2)[::-1])
            rows['swap']=dict(metrics=metrics(scale(switched),ty,net).mean(axis=0).tolist())
        if seed==0:
            weights[m]=dict(mean=mean.tolist(),std=std.tolist(),network=[(v.astype(int) if i<3 else v).tolist() for i,v in enumerate(net)])
        print(name,seed,m,epoch, np.round(test.mean(axis=0)[:,1],4),file=sys.stderr,flush=True)
    return rows,groups,weights

def summarize(parts,runs):
    lengths=parts[2][1]
    rows=[r[0] for r in runs]
    summary={}
    for m in MODES+['swap']:
        arr=np.array([r[m]['metrics'] for r in rows])
        summary[m]=dict(metrics=arr.mean(axis=0).tolist())
        if 'clean_hits_81' in rows[0][m]:
            for sub in ['after_start','carrier','controls']:
                summary[m][sub]=np.mean([r[m][sub] for r in rows],axis=0).tolist()
            summary[m]['mean_clean_hits_81']=np.mean([r[m]['clean_hits_81'] for r in rows],axis=0).tolist()
    contrasts={}
    def contrast(key,d):
        paired=d.sum(axis=1)/lengths.sum()
        ids=np.random.default_rng(824).integers(RUNS,size=(10000,RUNS))
        contrasts[key]=dict(delta=paired.mean(axis=0).tolist(),pairs=paired.tolist(),
             sequence_ci=old['interval'](d.mean(axis=0),lengths),
             run_ci=np.quantile(paired[ids].mean(axis=1),[.025,.975],axis=0).T.tolist())
    bymode={m:np.stack([r[1][m] for r in runs]) for m in MODES}
    o=bymode['ordered']
    for k in (4,13):
        i=K.index(k)
        delta=lambda x:x[:,:,i]-x[:,:,0]
        contrast('ordered_'+str(k)+'_minus_1',delta(o))
        for m in MODES[1:]:
            t=bymode[m]
            contrast('ordered_minus_'+m+'_'+str(k),o[:,:,i]-t[:,:,i])
            contrast('gain_vs_'+m+'_'+str(k),delta(o)-delta(t))
    return dict(split_sequences=[len(l) for _,l in parts],split_targets=[len(a) for a,_ in parts],runs=rows,
                summary=summary,contrasts=contrasts,first_weights=runs[0][2])

if __name__=='__main__':
    datasets=data(sys.argv[1])
    jobs=[(name,i,parts) for name,parts in datasets.items() for i in range(RUNS)]
    with ProcessPoolExecutor(max_workers=5) as pool:
        runs=list(pool.map(run_one,jobs))
    result=dict(id='BITNET-008',numpy=np.__version__,python=platform.python_version(),input_sha256=old['HASH'],
        primary='copy gain_vs_average_4, accuracy',columns=['loss_nats','accuracy_fraction'],loops=K,
        fits=len(jobs)*len(MODES),datasets={name:summarize(parts,runs[j*RUNS:(j+1)*RUNS]) for j,(name,parts) in enumerate(datasets.items())})
    print(json.dumps(result,separators=(',',':'),allow_nan=False))
