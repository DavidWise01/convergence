"""Sequential reference. python3 bitnet-006-check.py names.txt results.json
Keep bitnet-004.py through bitnet-006.py in the same directory.
"""
import sys,json,runpy
from pathlib import Path
lab=runpy.run_path(str(Path(__file__).with_name('bitnet-006.py')))
import numpy as np

def check(ok):
    if not ok:raise ValueError('replay mismatch')

def reference(part,n):
    a,lengths=part
    codes=lab['old']['alphabet'](27 if n==26 else 3,0)
    k=codes.shape[1]
    x=np.empty((len(a),7,k*6))
    ix=0
    for size in lengths:
        memory=np.zeros((7,2*k))
        for t in range(size):
            if t:check(np.array_equal(a[ix,:3],a[ix-1,1:]))
            elif n==26:check(not a[ix,:3].any())
            l,c,r=codes[a[ix,:3]].astype(float)
            s=l+c+r
            d=l-r
            q=(s**2+d**2)/9
            # Polarization identity, independent of the positive-part implementation.
            u=(s*abs(s)+d*abs(d))/9
            rev=(s*abs(s)-d*abs(d))/9
            pairs=[((q+u)/2,(q-u)/2),(s*s/9,d*d/9),((q+rev)/2,(q-rev)/2),
                   (s/3,d/2),(l,abs(l)),((abs(l)+l)/2,(abs(l)-l)/2),
                   (q,(abs(l)+abs(c)+abs(r))/3)]
            x[ix,:,:4*k]=np.concatenate([l,c,r,q])
            x[ix,:,4*k:]=memory
            memory=(memory+np.array(pairs).reshape(7,-1))/2
            ix+=1
    check(ix==len(a))
    return x

def verify(part,n,record):
    x=reference(part,n)
    y=part[0][:,3]-(n==26)
    check(y.min()==0 and y.max()==n-1)
    coded=lab['encode'](part,lab['old']['alphabet'](27 if n==26 else 3,0))
    for i,key in enumerate(['dual','unsigned','mirror','linear','signed','split','count','swap','equalize','clear']):
        m=key if i<7 else 'dual'
        w,b,v,d=map(np.array,record['first_weights'][m])
        check(w.size+v.size==record['matrix_entries'])
        check(np.isin(w,[-1,0,1]).all() and np.isin(v,[-1,0,1]).all())
        inputs=x[:,i if i<7 else 0].copy()
        check(np.allclose(inputs,lab['prev']['inputs'](coded,m),atol=2e-7,rtol=0))
        k=inputs.shape[1]//6
        mm=inputs[:,4*k:].reshape(len(y),2,k)
        if key=='swap':mm[:]=mm[:,::-1].copy()
        if key=='equalize':mm[:]=mm.mean(axis=1,keepdims=True)
        if key=='clear':mm[:]=0
        z=np.tanh(inputs@(w/3)+b)@(v/4)+d
        p=np.exp(z-z.max(axis=1,keepdims=True))
        p/=p.sum(axis=1,keepdims=True)
        score=record['runs'][0][key]
        check(abs(score['loss']+np.log(p[np.arange(len(y)),y]).mean())<1e-6)
        check(abs(score['accuracy']-np.mean(p.argmax(axis=1)==y))<1e-10)
        for metric in ['loss','accuracy']:
            check(abs(np.mean([r[key][metric] for r in record['runs']])-record['summary'][key][metric])<1e-10)
    print(len(y),'targets, seven models and three inference interventions verified')

if __name__=='__main__':
    result=json.loads(Path(sys.argv[2]).read_text())
    result=result.get('results',result)
    for name,group in lab['data'](sys.argv[1]).items():
        verify(group[2],26 if name=='letters' else 3,result['datasets'][name])
