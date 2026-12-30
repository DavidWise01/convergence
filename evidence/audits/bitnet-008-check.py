"""Independent replay. python3 bitnet-008-check.py names.txt results.json
Place audits 004 to 008 alongside this file. Accepts raw results or published record.
"""
from pathlib import Path
import sys,json,runpy,itertools
lab=runpy.run_path(str(Path(__file__).with_name('bitnet-008.py')))
import numpy as np
check=lab['check']
def gradient_test():
    rng=np.random.default_rng(2008)
    x=rng.normal(size=(11,8))
    y=rng.integers(3,size=len(x))
    net=[w.astype(float) for w in lab['init'](rng,8,3)]
    net[5][:]=rng.normal(size=48)*.3
    err=[]
    for k in [1,4,13]:
        grads=lab['gradients'](x,y,net,k)
        def loss():
            p=lab['forward'](x,net,k)[0]
            return -np.log(p[np.arange(len(y)),y]).mean()
        for a,g in zip(net,grads):
            d=rng.normal(size=a.shape)
            d/=np.linalg.norm(d)
            orig=a.copy()
            a[:]=orig+1e-5*d
            plus=loss()
            a[:]=orig-1e-5*d
            minus=loss()
            a[:]=orig
            err.append(abs((plus-minus)/2e-5-np.sum(g*d)))
    check(max(err)<1e-7)
    print(len(err),'directional derivatives, maximum error',max(err))

def inputs(part,letters):
    a,lengths=part
    codes=np.array(list(itertools.product([-1,0,1],repeat=3))) if letters else np.arange(-1,2)[:,None]
    features={m:[] for m in lab['MODES']}
    pos=0
    for length in lengths:
        last=avg=np.zeros(4*codes.shape[1])
        older=np.zeros(codes.shape[1])
        for j in range(length):
            row=a[pos]
            if j:check(np.array_equal(row[:3],a[pos-1,1:]))
            tri=codes[row[:3]]
            w=np.array([lab['seven']['witness'](t) for t in tri.T]).T.flatten()/9
            raw=np.concatenate([older,tri.flatten()])
            features['ordered'].append(np.concatenate([last,w]))
            features['average'].append(np.concatenate([avg,w]))
            features['direct'].append(np.concatenate([raw,abs(raw)]))
            features['current'].append(np.tile(w,2))
            last,avg,older=w,(avg+w)/2,tri[0]
            pos+=1
    check(pos==len(a))
    return {k:np.array(v) for k,v in features.items()},a[:,3]-int(letters)

def replay(x,y,model):
    w,r,v,b,g,t,d=[np.array(u) for u in model['network']]
    for m in (w,r,v):check(np.isin(m,[-1,0,1]).all())
    z=((x-model['mean'])/model['std'])@(w/np.sqrt(len(w)))+b
    h=np.zeros_like(z)
    results=[]
    for i in range(1,14):
        u=np.tanh(h@(r/7)+z)
        alpha=.5+.5*np.tanh((g+t*h)/2)
        h=(1-alpha)*h+alpha*u
        if i in lab['K']:
            logits=h@(v/5)+d
            e=np.exp(logits-logits.max(axis=1,keepdims=True))
            loss=np.log(e.sum(axis=1))-np.log(e[np.arange(len(y)),y])
            results.append([loss.mean(),np.mean(logits.argmax(axis=1)==y)])
    return np.array(results)

def verify(name,part,record):
    f,y=inputs(part,name=='letters')
    ref=lab['encode'](part,lab['old']['alphabet'](27 if name=='letters' else 3,0))[0]
    for key in f:check(np.allclose(f[key],ref[key],atol=2e-7,rtol=0))
    f['swap']=np.hstack(np.hsplit(f['ordered'],2)[::-1])
    errors=[]
    for key,x in f.items():
        row=replay(x,y,record['first_weights']['ordered' if key=='swap' else key])
        errors.extend(abs(row-record['runs'][0][key]['metrics']))
        mean=np.mean([r[key]['metrics'] for r in record['runs']],axis=0)
        check(np.allclose(mean,record['summary'][key]['metrics'],atol=1e-12,rtol=0))
    err=np.max(errors,axis=0)
    print(name,len(errors),'replayed evaluations. Max loss and accuracy error',err)
    check(err[0]<1e-6 and err[1]<1e-10)
    if name=='copy':
        xs=np.array(list(itertools.product([-1,0,1],repeat=4)))
        for key in lab['MODES']:
            clean,_=lab['clean_probe']()
            p=replay(clean[key],xs[:,0]+1,record['first_weights'][key])
            check(np.array_equal(np.rint(81*p[:,1]),record['runs'][0][key]['clean_hits_81']))
        print('28 clean probe evaluations verified')
        controls=[]
        for pos in itertools.combinations(range(1,11),5):
            bits=[int(j in pos or j==0) for j in range(12)]
            if sum(abs(b-a) for a,b in zip(bits,bits[1:]))==5:controls.append(bits)
        pulse=list(map(int,'111011010000'))
        controls.remove(pulse)
        check(len(controls)==99)
        rows=[]
        for bits in [pulse]+controls:
            ids=[v+1 for v in bits]
            rows.extend([ids[j:j+3]+[ids[(j+3)%12]] for j in range(10)])
        f,_=inputs((np.array(rows),np.full(100,10)),False)
        y=np.array([np.roll(bits,1)[:10] for bits in [pulse]+controls]).flatten()+1
        for key in lab['MODES']:
            for sub,ix in [('carrier',np.arange(1,10)),('controls',np.arange(10,1000)[np.arange(10,1000)%10!=0])]:
                m=replay(f[key][ix],y[ix],record['first_weights'][key])
                check(np.allclose(m,record['runs'][0][key][sub],atol=1e-6,rtol=0))
        print('56 carrier and matched control evaluations verified')

if __name__=='__main__':
    gradient_test()
    result=json.loads(Path(sys.argv[2]).read_text())
    for name,parts in lab['data'](sys.argv[1]).items():
        verify(name,parts[2],result.get('results',result)['datasets'][name])
