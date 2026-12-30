"""BITNET-005. Run alongside bitnet-004.py with python3 bitnet-005.py names.txt > results.json
Input https://github.com/karpathy/makemore/blob/8f79bd0126eaef5eb82d346c9f85ae20ea1c476a/names.txt
Reuses 004's validated data split, encoding, forward pass and bootstrap. No network.
"""
import runpy,sys,json,platform
from pathlib import Path
old=runpy.run_path(str(Path(__file__).with_name("bitnet-004.py")))
import numpy as np
forward,require=old['forward'],old['require']
modes=['trace','reset','lag','count','left','right','signed','static','clock']
# Clock added after the eight-mode comparison. Original primary test: trace vs count on held-out names, token loss.
def delayed(n,seed):
    """With probability .8 copy the symbol four steps back. Otherwise draw a fresh trit.
    Start each sequence at three symbols so the first prediction is independent.
    """
    r=np.random.default_rng(seed)
    v=r.integers(3,size=(n,51),dtype=np.int32)
    for j in range(4,51):
        copy=r.random(n)<.8
        v[copy,j]=v[copy,j-4]
    return np.lib.stride_tricks.sliding_window_view(v,4,axis=1).reshape(-1,4).copy(),np.full(n,48)

def encode(part,codes):
    a,lengths=part
    tri=codes[a[:,:3]]
    l,c,r=tri.transpose(1,0,2)
    s2=(l+c+r)**2
    q=(s2+(l-r)**2)/9
    k=(l*l+c*c+r*r)/3
    base=np.column_stack([tri.reshape(len(a),-1),q])
    starts=np.cumsum(lengths)-lengths
    prior=np.column_stack((q,k,(s2+(c-r)**2)/9,(s2+(l-c)**2)/9,l))
    # Only previous windows enter the trace. Every sequence starts from zero.
    ix=starts
    memory=np.zeros_like(prior)
    lag=np.zeros_like(q)
    for j in range(1,int(max(lengths))):
        ix=starts[lengths>j]+j
        lag[ix]=q[ix-1]
        memory[ix]=.5*(memory[ix-1]+prior[ix-1])
    require(not memory[starts].any() and not lag[starts].any())
    # Exploratory control with the identical decay and a constant input of one.
    age=np.arange(len(a))-np.repeat(starts,lengths)
    clock=np.broadcast_to((1.-np.exp2(-age.astype(float))).astype("f")[:,None],q.shape)
    return base,dict(zip(['trace','count','left','right','signed'],np.split(memory,5,axis=1)),
                     reset=np.zeros_like(q),lag=lag,static=k,clock=clock),a[:,3],lengths

def inputs(e,m):
    return np.column_stack((e[0],e[1][m]))

def train(x,t,v,y,n,run):
    # Matched initialization and minibatches. Ternary validation checkpoints only.
    rng=np.random.default_rng(5000+run)
    pars=[rng.uniform(-.78,.78,(x.shape[1],64)).astype('f'),np.zeros(64,'f'),
          rng.uniform(-.78,.78,(64,n)).astype('f'),np.zeros(n,'f')]
    first=[np.zeros_like(p) for p in pars]
    second=[np.zeros_like(p) for p in pars]
    best=float('inf')
    for step in range(1,601):
        ids=rng.integers(len(x),size=1024)
        b=x[ids]
        net=[np.rint(p) if step>150 and i%2==0 else p for i,p in enumerate(pars)]
        h,dz=forward(b,net)
        dz[np.arange(len(b)),t[ids]]-=1
        dz/=len(b)
        dh=(dz@net[2].T)*(1-h*h)/4
        grads=[b.T@dh/3,dh.sum(axis=0),h.T@dz/4,dz.sum(axis=0)]
        alpha=.026 if step<=150 else .007 if step<=450 else .0015
        for i,(par,g) in enumerate(zip(pars,grads)):
            first[i]=.9*first[i]+.1*g
            second[i]=.999*second[i]+.001*g*g
            par-=alpha*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1e-8)
            if i%2==0:np.clip(par,-1,1,out=par)
        if step>=150 and step%30==0:
            model=[np.rint(p) if i%2==0 else p.copy() for i,p in enumerate(pars)]
            p=forward(v,model)[1]
            loss=float(-np.log(p[np.arange(len(y)),y]).mean(dtype=float))
            if loss<best:best,epoch,saved=loss,step,model
    require(all(np.isin(p,[-1,0,1]).all() for p in saved[::2]))
    return saved,best,epoch

def scores(e,m,net,by_target=None):
    p=forward(inputs(e,m),net)[1]
    require(np.allclose(p.sum(axis=1),1,atol=1e-5))
    y,lengths=e[2:]
    raw=np.column_stack((-np.log(p[np.arange(len(y)),y].astype(float)),p.argmax(axis=1)==y))
    if by_target is not None:
        by_target[m]={k:raw[mask].mean(axis=0).tolist() for k,mask in [("letters",y!=0),("end",y==0)]}
    return np.add.reduceat(raw,np.cumsum(lengths)-lengths,axis=0)

def report(data,n):
    lengths=data[2][1]
    total=int(lengths.sum())
    out=dict(split_sequences=[len(l) for _,l in data],split_tokens=[len(a) for a,_ in data],
             runs=[],summary={},comparisons={},first_weights={})
    results={m:[] for m in modes+['trace_cut']}
    for run in range(5):
        codes=old['alphabet'](n,run)
        trainset,val,test=[encode(part,codes) for part in data]
        row={}
        by_target={} if n==27 else None
        for m in modes:
            net,best,step=train(inputs(trainset,m),trainset[2],inputs(val,m),val[2],n,run)
            if run==0:
                out['first_weights'][m]=[w.astype(int).tolist() if i%2==0 else w.tolist() for i,w in enumerate(net)]
            if m=='trace':results['trace_cut'].append(scores(test,'reset',net))
            r=scores(test,m,net,by_target)
            results[m].append(r)
            loss,acc=r.sum(axis=0)/total
            row[m]=dict(loss=loss,accuracy=acc,step=step,validation=best)
        out['runs'].append(row)
        if by_target is not None:out.setdefault('by_target',[]).append(by_target)
        print(n,run,[(k,round(v['loss'],4)) for k,v in row.items()],file=sys.stderr,flush=True)
    for m,arr in results.items():
        loss,acc=np.mean(arr,axis=0).sum(axis=0)/total
        out['summary'][m]=dict(loss=loss,accuracy=acc)
        if m!='trace':
            diffs=np.subtract(results['trace'],arr)
            delta=diffs.mean(axis=0)
            out['comparisons']['trace-'+m]=dict(delta=(delta.sum(axis=0)/total).tolist(),
                sequence_bootstrap=old['interval'](delta,lengths),paired_deltas=(diffs.sum(axis=1)/total).tolist())
    return out

def datasets(path):
    return dict(names=old['make_data'](path)['names'],
                delayed=[delayed(n,s) for n,s in [(2000,510),(250,511),(250,512)]])

if __name__=='__main__':
    out=dict(id='BITNET-005',numpy=np.__version__,python=platform.python_version(),
             input_sha256=old['HASH'],primary='names trace minus count, token cross entropy in nats',
             comparison_order=['loss_nats','accuracy_fraction'],fits=90,exploratory=["clock","by_target"],
             datasets={k:report(v,27 if k=='names' else 3) for k,v in datasets(sys.argv[1]).items()})
    print(json.dumps(out,separators=(',',':'),allow_nan=False))
