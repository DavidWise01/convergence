"""python3 bitnet-009-check.py results.json [weights_directory]
Needs NumPy. Runs independently of all training modules. Optional directory
is created by running python3 bitnet-009.py weights_directory > results.json.
"""
import os,sys,json,itertools
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np

def check(ok):
    if not ok:raise ValueError('replay mismatch')

def witness(x):
    a,b,c=x
    s=a+b+c
    d=a-c
    q=s*s+d*d
    u=s*abs(s)
    v=d*abs(d)
    return [(q+u+v)/18,(q-u-v)/18,(q+u-v)/18,(q-u+v)/18]

def feature(x,m):
    a,b,c,d=x
    if m=='ordered':return witness(x[:3])+witness(x[1:])
    if m=='direct':return list(x)+[abs(t) for t in x]
    out=[]
    for p,r in [(a+b+c,a-c),(b+c+d,b-d)]:out.extend((p,r,abs(p),abs(r)))
    return out

def play(x,path,train):
    with np.load(path) as f:
        mu,sd,w,r,v,b,g,t,d=[f['arr_'+str(i)].astype(float) for i in range(9)]
    check(np.allclose(mu,x[train].mean(0),atol=1e-7) and np.allclose(sd,np.maximum(x[train].std(0),.01),atol=1e-7))
    for mat in [w,r,v]:check(np.isin(mat,[-1,0,1]).all())
    fixed=(x-mu)/sd@(w/np.sqrt(8))+b
    h=np.zeros_like(fixed)
    ys=[]
    for i in range(1,14):
        step=(1+np.tanh(.5*(g+h*t)))/2
        h=h*(1-step)+step*np.tanh(h@(r/7)+fixed)
        if i in [1,2,3,4,5,8,13]:
            z=h@(v/5)+d
            e=np.exp(z-z.max(axis=1,keepdims=True))
            ys.append(e/e.sum(axis=1,keepdims=True))
    return np.array(ys)

def verify(record,folder):
    x=list(itertools.product([-1,0,1],repeat=4))
    y=np.array([a+1 for a,b,c,d in x])
    check(record['patterns']==list(map(list,x)) and record['loops']==[1,2,3,4,5,8,13])
    models=0
    held=0
    maxerr=0
    for kind in ['patterns','previous','current','both','matched']:
        p=record['protocols'][kind]
        check(len(p['rows'])==45 and len(p['assignment'])==5)
        for m in ['ordered','signed','direct']:
            z=np.array([feature(t,m) for t in x])
            check(len(np.unique(z,axis=0))==81)
            scores=np.full((5,7,81),-1,int)
            seen=[];loss=[]
            for seed,part in enumerate(p['assignment']):
                ids=np.array(part)
                if kind in ['previous','current']:
                    keys=[tuple(witness(t[:3] if kind=='previous' else t[1:])) for t in x]
                    check(len(set(zip(keys,part)))==len(set(keys))==23)
                for fold in range(9):
                    test=np.where(ids==fold)[0]
                    val=np.where(ids==(fold+1)%9)[0]
                    train=np.setdiff1d(np.arange(81),np.r_[test,val])
                    for group,n in [(test,3),(val,3),(train,21)]:check(np.all(np.bincount(y[group],minlength=3)==n))
                    block=p['rows'][seed*9+fold]
                    check(np.array_equal(test,block['test']))
                    if kind in ['both','matched']:
                        check(part==record['protocols']['patterns']['assignment'][seed])
                        paired=record['protocols']['both']['rows'][seed*9+fold]
                        for k,pool in [('train',train),('validation_ids',val)]:
                            check(set(block[k])<=set(pool) and len(set(block[k]))==len(block[k])>0)
                            if kind=='both':
                                match=lambda i,j:any(witness(x[i][u:u+3])==witness(x[j][u:u+3]) for u in (0,1))
                                check(block[k]==[i for i in pool if not any(match(i,j) for j in test)])
                            else:check(sorted(y[block[k]])==sorted(y[paired[k]]))
                        train=np.array(block['train'])
                    else:
                        check(np.array_equal(train,block['train']) and np.array_equal(val,block['validation_ids']))
                    row=block[m]
                    pred=np.array([list(map(int,s)) for s in row['predictions']])
                    check(pred.shape==(7,9) and np.isin(pred,[0,1,2]).all())
                    scores[seed][:,test]=(pred==y[test])
                    seen.append(np.array(row['train_hits'])/len(train))
                    loss.append(row['test_loss'])
                    if folder:
                        out=play(z,Path(folder)/f'{kind}-{seed}-{fold}-{m}.npz',train)
                        check(np.array_equal(pred,out[:,test].argmax(axis=2)))
                        check(np.array_equal(row['train_hits'],(out[:,train].argmax(axis=2)==y[train]).sum(axis=1)))
                        err=abs(-np.log(out[:,test,y[test]]).mean(axis=1)-row['test_loss'])
                        maxerr=max(maxerr,err.max())
                        check(err.max()<5e-6)
                    models+=1
                    held+=pred.size
            check(scores.min()==0 or scores.min()==1)
            s=p['summary'][m]
            for key,actual in [('correct',scores.sum(axis=(0,2))),('by_repeat',scores.sum(axis=2)),
                ('train_accuracy',np.mean(seen,axis=0)),('test_loss',np.mean(loss,axis=0)),
                ('pattern_hits',scores.sum(axis=0)),('unanimous_correct',scores.all(axis=0).sum(axis=1)),
                ('never_correct',(scores.sum(axis=0)==0).sum(axis=1))]:
                check(np.allclose(actual,s[key],rtol=0,atol=1e-12))
    check(models==675 and held==42525)
    print(models,'fits,',held,'predictions verified. Full weight replay:',bool(folder),'Max loss error:',maxerr)

if __name__=='__main__':
    d=json.loads(Path(sys.argv[1]).read_text())
    verify(d.get('results',d),sys.argv[2] if len(sys.argv)>2 else None)
