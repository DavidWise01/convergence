"""BITNET-011. Keep 004–010 audits together. python3 bitnet-011.py [new_weights_dir] > data.json.
Append --alternate to reproduce the exploratory alternate reduction order.
Primary: two-pass zero vs baseline and each matched gate on ambiguous examples,
strict joint exclusion. Other splits, depths and ablations are descriptive.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import runpy,sys,json,platform
ten=runpy.run_path(str(Path(__file__).with_name('bitnet-010.py')))
import numpy as np
lab,nine,check,X,Y,K=[ten[k] for k in ['lab','nine','check','X','Y','K']]
WIDTH,STEPS,BATCH=[lab[k] for k in ['WIDTH','STEPS','BATCH']]
ALTERNATE='--alternate' in sys.argv[1:]
P=['joint','previous','current']
MODES=['base','zero','plus','minus','linear']
FULL=ten['MATS']['ordered']
# Signs of the signed sum and endpoint difference are recoverable
# separately from each reading. Never use the raw trits to drive a gate.
Z=np.array([[v for w in pair for v in lab['seven']['sd'](w)] for pair in ten['R']],dtype='f')
A=np.array([np.sum(np.all(Z[:,:2]==z[:2],axis=1))>3 for z in Z])
check(A.sum()==24 and (Z==np.array([[a+b+c,a-c,b+c+d,b-d] for a,b,c,d in X])).all())
CUES={'base':np.zeros_like(Z),'zero':(Z==0).astype('f'),'plus':(Z>0).astype('f'),
      'minus':(Z<0).astype('f'),'linear':Z/np.array([3,2,3,2],dtype='f')}
# BITNET-008 engine with a learned 4x48 additive offset to the update gate.
# The baseline's zero cue ensures all extra coefficients and their gradients stay zero.
def forward(x,net,k):
    w,r,v,b,g,t,d,c=net
    offset=x[:,8:]@c
    x=x[:,:8]
    u=x@w/np.sqrt(w.dtype.type(len(w)))+b
    h=np.zeros_like(u)
    tape=[]
    for i in range(k):
        y=np.tanh(u+(h@r)/7)
        gate=1/(1+np.exp(-(g+t*h+offset)))
        tape.append((h,y,gate))
        h=h+gate*(y-h)
    z=(h@v)/5+d
    e=np.exp(z-z.max(axis=1,keepdims=True))
    return e/e.sum(axis=1,keepdims=True),(tape,h)

def gradients(x,y,net,k):
    w,r,v,b,g,t,d,c=net
    p,(tape,h)=forward(x,net,k)
    p[np.arange(len(y)),y]-=1
    p/=len(y)
    dv=h.T@p/5
    dh=p@v.T/5
    dr=np.zeros_like(r)
    du=np.zeros_like(h)
    dg=np.zeros_like(g)
    dc=np.zeros_like(c)
    if ALTERNATE:per_sample=np.zeros_like(h)
    dt=np.zeros_like(t)
    for last,proposed,gate in reversed(tape):
        a=dh*(proposed-last)*gate*(1-gate)
        z=dh*gate*(1-proposed**2)
        if ALTERNATE:per_sample+=a
        else:
            dg+=a.sum(axis=0)
            dc+=x[:,8:].T@a
        dt+=(a*last).sum(axis=0)
        du+=z
        dr+=last.T@z/7
        dh=dh*(1-gate)+a*t+z@r.T/7
    if ALTERNATE:
        dg=per_sample.sum(axis=0)
        dc=x[:,8:].T@per_sample
    return [x[:,:8].T@du/np.sqrt(w.dtype.type(len(w))),dr,dv,du.sum(axis=0),dg,dt,p.sum(axis=0),dc]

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
    pars=init(rng,8,n)+[np.zeros((4,WIDTH),dtype=x.dtype)]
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


def one(job):
    key,seed,f,directory=job
    tr,va,te=ten['split'](key,seed,f)
    ti,ty=nine['noisy'](tr)
    vi,vy=nine['noisy'](va)
    init=3000+seed*27+f if key=='joint' else 1000+seed*9+f
    mu=FULL[tr].mean(0,dtype=float).astype('f')
    sd=np.maximum(FULL[tr].std(0,dtype=float).astype('f'),.01)
    inp=(FULL-mu)/sd
    row=dict(train=tr.tolist(),validation=va.tolist(),test=te.tolist(),seed=init)
    for m in MODES:
        x=np.hstack((inp,CUES[m]))
        net,loss,epoch=fit(x[ti],ty,x[vi],vy,3,init)
        check(bool(np.any(net[-1]))==(m!='base'))
        if directory:np.savez(Path(directory)/f'{key}-{seed}-{f}-{m}.npz',mu,sd,*net)
        out=dict(step=epoch,val=loss,on=[],off=[])
        for state in ['on','off']:
            probe=x[te].copy()
            if state=='off':probe[:,8:]=0
            for k in K:
                p=forward(probe,net,k)[0]
                check(np.isfinite(p).all())
                out[state].append(''.join(str(i) for i in p.argmax(1)))
        row[m]=out
    print(key,seed,f,file=sys.stderr,flush=True)
    return row

def report(rows):
    nf=len(rows)//5
    summary={}
    for m in MODES:
        summary[m]={}
        for state in ['on','off']:
            grid=np.full((5,len(K),81),-1,int)
            for i,r in enumerate(rows):
                pred=np.array([list(map(int,s)) for s in r[m][state]])
                grid[i//nf][:,r['test']]=pred
            check(grid.min()>=0)
            correct=grid==Y
            summary[m][state]={name:correct[:,:,mask].sum(2).tolist() for name,mask in
                        [('all',np.ones(81,bool)),('ambiguous',A),('unique',~A)]}
    return dict(folds=nf,rows=rows,summary=summary)

if __name__=='__main__':
    paths=[p for p in sys.argv[1:] if p!='--alternate']
    directory=paths[0] if paths else None
    if directory:Path(directory).mkdir(exist_ok=False)
    jobs=[(key,s,f,directory) for key in P for s in range(5) for f in range(27 if key=='joint' else 9)]
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(one,jobs,chunksize=1))
    result=dict(id='BITNET-011',numpy=np.__version__,python=platform.python_version(),loops=K,patterns=X.tolist(),
        ambiguous=np.where(A)[0].tolist(),models=len(jobs)*len(MODES),modes=MODES,
        protocols={key:report([r for job,r in zip(jobs,rows) if job[0]==key]) for key in P})
    print(json.dumps(result,separators=(',',':'),allow_nan=False))
