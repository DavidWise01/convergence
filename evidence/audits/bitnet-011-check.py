"""Python + NumPy, independent of training files. Run
python3 bitnet-011-check.py data.json [weights_dir [010_record.json [010_weights_dir [alternate.json]]]]
Published records with nested results and raw trainer JSON are both supported.
"""
from pathlib import Path
import os,sys,json,itertools
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np

def require(cond):
    if not cond:raise ValueError('failed verification')

def load(path):
    data=json.loads(Path(path).read_text())
    return data.get('results',data)

def reading(a,b,c):
    s,d=a+b+c,a-c
    u,v=s*abs(s),d*abs(d)
    q=s*s+d*d
    return tuple((q+i*u+j*v)/18. for i,j in [(1,1),(-1,-1),(1,-1),(-1,1)])

X=list(itertools.product([-1,0,1],repeat=4))
Y=np.array([a+1 for a,b,c,d in X])
R=[(reading(a,b,c),reading(b,c,d)) for a,b,c,d in X]
W=np.array([a+b for a,b in R])
raw=np.array([(a+b+c,a-c,b+c+d,b-d) for a,b,c,d in X])
cues=dict(base=raw*0,zero=raw==0,plus=raw>0,minus=raw<0,linear=raw/[3,2,3,2])
A=np.array([len({x[0] for x,q in zip(X,R) if q[0]==p[0]})==2 for p in R])
L=[1,2,3,4,5,8,13]
def replay(path,train,mode,prior_path=None):
    with np.load(path) as archive:
        arrays=[archive['arr_'+str(j)] for j in range(10)]
    if prior_path:
        with np.load(prior_path) as old:
            require(all(np.array_equal(a,old['arr_'+str(j)]) for j,a in enumerate(arrays[:-1])))
    mu,scale,w,r,v,b,g,t,d,c=[a.astype(float) for a in arrays]
    require(all(np.isfinite(a).all() for a in arrays))
    require(np.allclose(mu,W[train].mean(0),rtol=0,atol=1e-7))
    require(np.allclose(scale,np.maximum(.01,W[train].std(0)),rtol=0,atol=1e-7))
    require(c.shape==(4,48) and (np.count_nonzero(c)==0)==(mode=='base'))
    for mat,shape in [(w,(8,48)),(r,(48,48)),(v,(48,3))]:
        require(mat.shape==shape and np.isin(mat,[-1,0,1]).all())
    fixed=(W-mu)/scale@(w/np.sqrt(8))+b
    # Batch normal and offset-disabled inference. Same checkpoint for both.
    shift=np.stack((cues[mode]@c,np.zeros_like(fixed)))
    h=np.zeros_like(shift)
    outs=[]
    for k in range(1,14):
        gate=.5+.5*np.tanh(.5*(g+h*t+shift))
        h=(1-gate)*h+gate*np.tanh(h@(r/7)+fixed)
        if k in L:
            z=h@(v/5)+d
            e=np.exp(z-z.max(axis=-1,keepdims=True))
            outs.append(e/e.sum(axis=-1,keepdims=True))
    return np.stack(outs,axis=1)

def cue_bound(y,cue,mask):
    # Oracle lookup on the entire selected finite population, without a train/test split.
    # Every coordinate tuple maps to its most frequent target. This bounds accuracy
    # of any fixed deterministic lookup seeing only this cue.
    groups={}
    for i in np.where(mask)[0]:
        key=tuple(cue[i])
        counts=groups.setdefault(key,[0,0,0])
        counts[y[i]]+=1
    return [len(groups),sum(max(row) for row in groups.values()),int(mask.sum())]

def bounds():
    require(np.array_equal(X,(-np.array(X)[::-1]).tolist()))
    require(np.array_equal(cues['zero'],cues['zero'][::-1]))
    require(np.array_equal(A,A[::-1]))
    out={m:{k:cue_bound(Y,cue,mask) for k,mask in [('ambiguous',A),('unique',~A),('all',np.ones(81,bool))]}
         for m,cue in cues.items()}
    require(out['zero']['ambiguous']==[6,12,24] and out['zero']['all']==[12,31,81])
    return out

def verify(data,folder=None,prior=None,old_folder=None):
    require(data['id']=='BITNET-011' and data['loops']==L and data['patterns']==list(map(list,X)))
    require(data['modes']==list(cues) and len(set(R))==81)
    require(data['ambiguous']==np.where(A)[0].tolist() and A.sum()==24)
    require(set(data['protocols'])=={'previous','current','joint'})
    if prior:require(prior['id']=='BITNET-010' and prior['patterns']==data['patterns'] and prior['loops']==L)
    models=predictions=ablations=matched=0
    max_loss=0.
    for key,slots,nf in [('joint',(0,1),27),('previous',(0,),9),('current',(1,),9)]:
        group=data['protocols'][key]
        require(group['folds']==nf and len(group['rows'])==nf*5)
        grids={m:np.full((2,5,7,81),-1,int) for m in cues}
        for i,row in enumerate(group['rows']):
            seed,fold=divmod(i,nf)
            train,val,test=[row[q] for q in ['train','validation','test']]
            for ids in [train,val,test]:
                require(ids==sorted(set(ids)) and set(ids)<=set(range(81)) and set(Y[ids])=={0,1,2})
            require(len(set(train+val+test))==len(train+val+test))
            require(np.all(np.bincount(Y[test])==27//nf))
            ban={R[j][u] for j in test for u in slots}
            require(sorted(train+val)==[j for j,p in enumerate(R) if ban.isdisjoint(p)])
            if key=='joint':require(np.all(np.bincount(Y[val])==3))
            else:require(test==[j for j,p in enumerate(R) if p[slots[0]] in ban])
            require(row['seed']==(3000 if nf==27 else 1000)+i)
            if prior:
                old=prior['protocols'][key]['rows'][i]
                require([train,val,test,row['seed']]==[old[k] for k in ['train','validation_ids','test','fit_seed']])
                require(row['base']['on']==old['ordered']['predictions'])
                matched+=1
            for mode,cue in cues.items():
                a=row[mode]
                require(a['step'] in [140,245,350,455,560] and 0<=a['val']<float('inf'))
                pred=np.array([[list(map(int,q)) for q in a[state]] for state in ['on','off']])
                require(pred.shape==(2,7,len(test)) and np.isin(pred,[0,1,2]).all())
                subset=~cue[test].any(axis=1)
                require(np.array_equal(pred[0][:,subset],pred[1][:,subset]))
                grids[mode][:,seed][:,:,test]=pred
                if folder:
                    prefix=f'{key}-{seed}-{fold}-'
                    ref=Path(old_folder)/(prefix+'ordered.npz') if old_folder and mode=='base' else None
                    out=replay(Path(folder)/(prefix+mode+'.npz'),train,mode,ref)
                    require(np.array_equal(pred,out[:,:,test].argmax(axis=3)))
                    loss=-np.log(out[0][:,val])
                    expected=(12*loss[:,range(len(val)),Y[val]]+loss.sum(axis=2)).mean()/15
                    max_loss=max(max_loss,abs(expected-a['val']))
                    require(max_loss<1e-5)
                models+=1
                predictions+=pred[0].size
                if mode!='base':ablations+=pred[1].size
        for mode,z in grids.items():
            require(z.min()>=0)
            for idx,state in enumerate(['on','off']):
                for name,mask in [('all',np.ones(81,bool)),('ambiguous',A),('unique',~A)]:
                    hits=(z[idx]==Y)[:,:,mask].sum(2)
                    require(group['summary'][mode][state][name]==hits.tolist())
    require(models==data['models']==1125 and predictions==42525 and ablations==34020)
    print('Verified fits',models,'primary and secondary predictions',predictions,'additional ablations',ablations)
    print('Weight replay',bool(folder),'max validation loss error',max_loss,'prior splits and predictions',matched,
          'prior array comparison',bool(folder and old_folder))

def compare_orders(record,alternate):
    # Require identical splits and check reported sensitivity rows when present.
    other=load(alternate)
    verify(other)
    for k,group in record['results']['protocols'].items():
        g=other['protocols'][k]
        ref=record['sensitivity'][k]
        require(g['summary']==ref['alternate_summary'])
        for row,alt in zip(group['rows'],g['rows']):
            require(all(row[f]==alt[f] for f in ['test','train','validation','seed']))
        for m in cues:
            pairs=[(x,y) for row,alt in zip(group['rows'],g['rows'])
                   for s,t in zip(row[m]['on'],alt[m]['on']) for x,y in zip(s,t)]
            require([sum(x!=y for x,y in pairs),len(pairs)]==ref['changed_over_total'][m])
    print('Alternate summary and changed predictions verified')

if __name__=='__main__':
    args=sys.argv[1:]
    print('Cue-only oracle',bounds())
    verify(load(args[0]),args[1] if len(args)>1 else None,load(args[2]) if len(args)>2 else None,
           args[3] if len(args)>3 else None)
    if len(args)>4:compare_orders(json.loads(Path(args[0]).read_text()),args[4])
