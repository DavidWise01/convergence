"""BITNET-006. Run python3 bitnet-006.py names.txt > results.json next to 004 and 005.
Same pinned source as 004. No End labels in training, validation or testing.
Primary endpoint: letter cross-entropy of dual minus unsigned. Lower is better.
"""
import runpy,sys,json,platform,itertools
from pathlib import Path
prev=runpy.run_path(str(Path(__file__).with_name("bitnet-005.py")))
old=prev['old']
import numpy as np
require=old['require']
MODES=['dual','unsigned','mirror','linear','signed','split','count']
RUNS=10

def data(path):
    def letters(part):
        a,lengths=part
        require(np.array_equal(np.flatnonzero(a[:,3]==0),np.cumsum(lengths)-1))
        return a[a[:,3]!=0],lengths-1
    return {'letters':list(map(letters,old['make_data'](path)['names'])),
            'copy':[prev['delayed'](n,s) for n,s in [(2000,610),(250,611),(250,612)]]}

def channels(l,c,r):
    s,d=l+c+r,l-r
    def up(x):return np.maximum(x,0)**2
    q=(s*s+d*d)/9
    pair=lambda a,b:np.column_stack([a,b])
    pairs={
        'dual':pair((up(s)+up(d))/9,(up(-s)+up(-d))/9),
        'unsigned':pair(s*s/9,d*d/9),
        'mirror':pair((up(s)+up(-d))/9,(up(-s)+up(d))/9),
        'linear':pair(s/3,d/2),
        'signed':pair(l,abs(l)),
        'split':pair(np.maximum(l,0),np.maximum(-l,0)),
        'count':pair(q,(l*l+c*c+r*r)/3)}
    for m in ['dual','unsigned','mirror']:
        a,b=np.hsplit(pairs[m],2)
        require(np.allclose(a+b,q))
    return q,pairs

def encode(part,codes):
    a,lengths=part
    tri=codes[a[:,:3]]
    l,c,r=tri.transpose(1,0,2)
    q,pairs=channels(l,c,r)
    base=np.column_stack([tri.reshape(len(a),-1),q])
    payload=np.hstack(list(pairs.values()))
    trace=np.zeros_like(payload)
    start=np.cumsum(lengths)-lengths
    for j in range(1,int(lengths.max())):
        ix=start[lengths>j]+j
        trace[ix]=.5*(trace[ix-1]+payload[ix-1])
    require(not trace[start].any())
    target=a[:,3]-int(len(codes)==27)
    return base,dict(zip(pairs,np.hsplit(trace,len(pairs)))),target,lengths

def score(e,m,net,action='normal'):
    x=prev['inputs'](e,m)
    if action!='normal':
        a,b=np.hsplit(x[:,e[0].shape[1]:],2)
        if action=='swap':a[:],b[:]=b.copy(),a.copy()
        elif action=='equalize':a[:]=b[:]=.5*(a+b)
        elif action=='clear':a[:]=b[:]=0
        else:raise ValueError(action)
    p=prev['forward'](x,net)[1]
    require(np.allclose(p.sum(axis=1),1,atol=1e-5))
    y,lengths=e[2:]
    raw=np.column_stack([-np.log(p[np.arange(len(y)),y].astype(float)),p.argmax(axis=1)==y])
    return np.add.reduceat(raw,np.cumsum(lengths)-lengths,axis=0)

def report(parts,n):
    lengths=parts[2][1]
    total=int(lengths.sum())
    out=dict(split_sequences=[len(l) for _,l in parts],split_tokens=[len(a) for a,_ in parts],
             matrix_entries=64*((18 if n==26 else 6)+n),runs=[],summary={},comparisons={},first_weights={})
    arrays={m:[] for m in MODES+['swap','equalize','clear']}
    for run in range(RUNS):
        codes=old['alphabet'](27 if n==26 else 3,run)
        tr,va,te=[encode(p,codes) for p in parts]
        row={}
        for m in MODES:
            x=prev['inputs'](tr,m)
            net,best,step=prev['train'](x,tr[2],prev['inputs'](va,m),va[2],n,100+run)
            require(sum(w.size for w in net[::2])==out['matrix_entries'])
            if run==0:
                out['first_weights'][m]=[w.astype(int).tolist() if i%2==0 else w.tolist() for i,w in enumerate(net)]
            for key in ([m,'swap','equalize','clear'] if m=='dual' else [m]):
                scores=score(te,m,net,'normal' if key==m else key)
                arrays[key].append(scores)
                loss,acc=scores.sum(axis=0)/total
                row[key]=dict(loss=loss,accuracy=acc,step=step,validation=best)
        out['runs'].append(row)
        print(n,run,[(k,format(v['loss'],'.4f')) for k,v in row.items()],file=sys.stderr,flush=True)
    for m,arr in arrays.items():
        loss,acc=np.mean(arr,axis=0).sum(axis=0)/total
        out['summary'][m]=dict(loss=loss,accuracy=acc)
        if m=='dual':continue
        diff=np.subtract(arrays['dual'],arr)
        d=diff.mean(axis=0)
        paired=diff.sum(axis=1)/total
        # Two separate uncertainty sources. Second interval resamples runs, not sequences.
        ids=np.random.default_rng(6106).integers(RUNS,size=(10000,RUNS))
        out['comparisons']['dual-'+m]=dict(delta=(d.sum(axis=0)/total).tolist(),
            sequence_bootstrap=old['interval'](d,lengths),paired_deltas=paired.tolist(),
            run_bootstrap=np.quantile(paired[ids].mean(axis=1),[.025,.975],axis=0).T.tolist())
    return out

def census():
    v=np.array(list(itertools.product([-1,0,1],repeat=3)),dtype='f')
    q,src=channels(*v.T[:,:,None])
    rev=channels(*(-v).T[:,:,None])[1]['dual']
    require(np.array_equal(src['dual'][:,::-1],rev))
    require(np.allclose(src['dual'].sum(axis=1),q.ravel()))
    out={}
    for m,a in src.items():
        # Exploratory follow-up. Reveal two input trits along with the exact pair.
        keys=[len(np.unique(np.column_stack((np.delete(v,i,axis=1),a)),axis=0)) for i in range(3)]
        out[m]=dict(distinct_pairs=len(np.unique(a,axis=0)),
                    distinguish_inversion=int(np.any(a!=a[::-1],axis=1).sum()),
                    distinct_keys_when_hiding_L_C_R=keys)
    require(out['dual']['distinct_keys_when_hiding_L_C_R'][0]==27)
    return out

if __name__=='__main__':
    result=dict(id='BITNET-006',numpy=np.__version__,python=platform.python_version(),input_sha256=old['HASH'],
        primary='letters dual minus unsigned loss',comparison_order=['loss_nats','accuracy_fraction'],
        fits=RUNS*2*len(MODES),census=census(),
        datasets={k:report(p,26 if k=='letters' else 3) for k,p in data(sys.argv[1]).items()})
    print(json.dumps(result,separators=(',',':'),allow_nan=False))
