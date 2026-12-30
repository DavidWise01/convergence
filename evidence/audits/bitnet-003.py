"""BITNET-003 | Python 3.10+, no external packages.
Train a shared integer threshold network on binary frame labels by exact search.
All predictions for the reported scores are from held-out folds.
"""
import hashlib
import itertools as it
import json

T = list(it.product((-1, 0, 1), repeat=3))
S = (1, 1, 1)
D = (1, 0, -1)
C = (0, 1, 0)
POOL = [w for w in T if w > (0,0,0)]
TASKS = ['ground','between','sumzero','lattice','direction']
MODELS = ['sum','center','signed','magnitude','witness','learned','square','hybrid']
FOLDS = 5

def check(ok):
    if not ok:
        raise ValueError('audit invariant failed')

def truth(x):
    l,c,r = x
    return (x==(0,0,0), c==0 and l!=0 and r!=0, l+c+r==0,
            (l*r+c)%3==1, l>r)

def dot(w,x):
    return sum(a*b for a,b in zip(w,x))

def features(x,mode,w):
    s,t = sum(x),dot(w,x)
    if mode=='hybrid':
        return s,t,s*s+t*t
    if mode in ('witness','square'):
        t = s*s+t*t
    elif mode=='magnitude':
        t = abs(t)
    return s,t,0

def local(x,mode,net):
    w,lo,hi,a,b,u,v = net
    s,t,q = features(x,mode,w)
    # A pair of hard threshold neurons for each channel, then AND.
    # Unused constant-zero channels are padded with a pass-through range.
    return int(sum((s>=lo,-s>=-hi,t>=a,-t>=-b,q>=u,-q>=-v))>=6)

def frame(frame_ids,mode,net):
    return int(sum(local(T[i],mode,net) for i in frame_ids)>=1)

def projections(mode):
    return {'sum':[(0,0,0)], 'center':[C], 'signed':[D],
            'magnitude':[D], 'witness':[D], 'learned':POOL,'square':POOL,'hybrid':[D]}[mode]

def rectangles(vals):
    # Endpoints use the fixed trit alphabet. No target labels enter here.
    vals=sorted(set(vals))
    return list(it.combinations_with_replacement(vals,2))

def candidates(mode):
    out={}
    for w in projections(mode):
        pts=[features(x,mode,w) for x in T]
        bounds=[rectangles(col) for col in zip(*pts)]
        for (lo,hi),(a,b),(u,v) in it.product(*bounds):
            mask=sum(1<<i for i,(s,t,q) in enumerate(pts) if lo<=s<=hi and a<=t<=b and u<=q<=v)
            out.setdefault(mask,(w,lo,hi,a,b,u,v))
    out.setdefault(0,(projections(mode)[0],4,4,0,0,0,0))
    for mask,net in out.items():
        check(all(local(x,mode,net)==(mask>>i)&1 for i,x in enumerate(T)))
    return out

def fold(key):
    b=bytes(sorted(key))
    return int.from_bytes(hashlib.sha256(b'BITNET-003/v1/'+b).digest()[:8],'big')%FOLDS

def metrics(tp,fn,tn,fp):
    return dict(tp=tp,fn=fn,tn=tn,fp=fp,accuracy=(tp+tn)/(tp+tn+fp+fn),
                sensitivity=tp/(tp+fn),specificity=tn/(tn+fp),
                balanced=(tp/(tp+fn)+tn/(tn+fp))/2)

def exact_partners(mode,j):
    # The tightest box around all local positives contains no negatives
    # iff some box can solve the local rule. Independent of the frame fit.
    good=[]
    labels=[truth(x)[j] for x in T]
    for w in POOL:
        pts=[features(x,mode,w) for x in T]
        box=[(min(col),max(col)) for col in zip(*(p for p,y in zip(pts,labels) if y))]
        if [all(a<=z<=b for z,(a,b) in zip(p,box)) for p in pts]==labels:
            good.append(w)
    return good

def main():
    frames=list(it.product(range(27),repeat=3))
    n=len(frames)
    ids=[fold(row) for row in frames]
    groups=list(it.combinations_with_replacement(range(27),3))
    check(n==19683 and len(groups)==3654)
    check(all(fold(sorted(row))==f for row,f in zip(frames,ids)))
    universe=(1<<n)-1
    held=[sum(1<<i for i,f in enumerate(ids) if f==k) for k in range(FOLDS)]
    check(sum(m.bit_count() for m in held)==n and sum(held)==universe)
    occurs=[sum(1<<i for i,row in enumerate(frames) if j in row) for j in range(27)]
    for test in held:
        check(all(v&test and v&(universe^test) for v in occurs))
    def expand(mask):
        pred=0
        for i,v in enumerate(occurs):
            if mask>>i&1:
                pred|=v
        return pred
    report=dict(frames=n,groups=len(groups),fold_sizes=[x.bit_count() for x in held],
                group_counts=[sum(fold(g)==j for g in groups) for j in range(FOLDS)],
                candidate_counts={},tasks={})
    banks={}
    for mode in MODELS:
        nets=candidates(mode)
        report['candidate_counts'][mode]=len(nets)
        banks[mode]=[(expand(mask),net) for mask,net in nets.items()]
    for j,task in enumerate(TASKS):
        good=[i for i,x in enumerate(T) if truth(x)[j]]
        pos=expand(sum(1<<i for i in good))
        neg=universe^pos
        check(pos.bit_count()==n-(27-len(good))**3)
        result=dict(positive_addresses=[i-13 for i in good],positive_frames=pos.bit_count(),models={})
        for mode in MODELS:
            oof=0
            fitted=[]
            for k,test in enumerate(held):
                train=universe^test
                p,b=train&pos,train&neg
                np,nb=p.bit_count(),b.bit_count()
                check(np*nb>0 and pos&test and neg&test)
                # Equivalent to maximizing train balanced accuracy. First wins ties.
                pred,net=max(banks[mode],key=lambda z:(z[0]&p).bit_count()*nb-(z[0]&b).bit_count()*np)
                oof|=pred&test
                fitted.append(net)
            # Independent direct forward pass through the fitted threshold neurons.
            local_tables=[[local(x,mode,net) for x in T] for net in fitted]
            for idx,(row,k) in enumerate(zip(frames,ids)):
                pred=int(sum(local_tables[k][z] for z in row)>=1)
                check(pred==(oof>>idx)&1)
            m=metrics((oof&pos).bit_count(),(pos&~oof).bit_count(),
                      (neg&~oof).bit_count(),(oof&neg).bit_count())
            m['nets']=fitted
            result['models'][mode]=m
        report['tasks'][task]=result
    report['exact_local_partners']={mode:{task:exact_partners(mode,j) for j,task in enumerate(TASKS)}
                                    for mode in ('learned','square')}
    check(report['exact_local_partners']['square']['between']==[D])
    report['frame_folds']=''.join(map(str,ids))
    report['forward_checks']=len(MODELS)*len(TASKS)*n
    return report

if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
