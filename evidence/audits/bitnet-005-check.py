"""Independent sequential replay. python3 bitnet-005-check.py names.txt results.json
Keep 004 and 005 training scripts in the same folder.
"""
import json,sys,runpy
from pathlib import Path
lab=runpy.run_path(str(Path(__file__).with_name("bitnet-005.py")))
import numpy as np

def check(condition):
    if not condition:raise ValueError('replay mismatch')

def replay(part,n):
    data,lengths=part
    codes=lab['old']['alphabet'](n,0)
    buf=np.empty((len(data),5*codes.shape[1],9),dtype='f')
    pos=0
    for length in lengths:
        state=np.zeros((5,codes.shape[1]))
        clock=np.zeros(codes.shape[1])
        lag=np.zeros(codes.shape[1])
        for j in range(length):
            if j:check(np.array_equal(data[pos,:3],data[pos-1,1:]))
            l,c,r=codes[data[pos,:3]].astype(float)
            common=(l+c+r)**2
            q=(common+(l-r)**2)/9
            count=(abs(l)+abs(c)+abs(r))/3
            features=[state[0],q*0,lag,state[1],state[2],state[3],state[4],count,clock]
            clock=(clock+1)/2
            buf[pos]=np.stack([np.concatenate([l,c,r,q,m]) for m in features],axis=1)
            state=(state+np.stack([q,count,(common+(c-r)**2)/9,(common+(l-c)**2)/9,l]))/2
            lag=q
            pos+=1
    check(pos==len(data))
    return buf

def check_data(part,n,record):
    buf=replay(part,n)
    y=part[0][:,3]
    x=lab['encode'](part,lab['old']['alphabet'](n,0))
    for k,mode in enumerate(lab['modes']):
        w,b,v,d=[np.array(a) for a in record['first_weights'][mode]]
        check(np.isin(w,[-1,0,1]).all() and np.isin(v,[-1,0,1]).all())
        check(np.allclose(buf[:,:,k],lab['inputs'](x,mode),atol=2e-7,rtol=0))
        z=np.tanh(buf[:,:,k]@(w/3)+b)@(v/4)+d
        p=np.exp(z-z.max(axis=1,keepdims=True))
        p/=p.sum(axis=1,keepdims=True)
        score=record['runs'][0][mode]
        check(abs(score['loss']+np.log(p[np.arange(len(y)),y]).mean())<1e-6)
        check(abs(score['accuracy']-np.mean(z.argmax(axis=1)==y))<1e-10)
        for metric in ['loss','accuracy']:
            check(abs(np.mean([row[mode][metric] for row in record['runs']])-record['summary'][mode][metric])<1e-10)
    print('Replayed',len(y),'targets for nine first-run models')

if __name__=='__main__':
    result=json.loads(Path(sys.argv[2]).read_text())
    result=result.get('results',result)
    for name,group in lab['datasets'](sys.argv[1]).items():
        check_data(group[2],27 if name=='names' else 3,result['datasets'][name])
