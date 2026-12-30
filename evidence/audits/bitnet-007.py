"""BITNET-007. Python 3.10+, standard library. Run python3 bitnet-007.py > results.json
All four channel values below are integer numerators (9 times BITNET-006 channels).
"""
from collections import Counter, defaultdict
from itertools import product, combinations
from math import isqrt
import json

T=(-1,0,1)

def check(condition):
    if not condition: raise AssertionError("qualification failure")

def witness(x):
    l,c,r=x
    s,d=l+c+r,l-r
    def pos(t):return max(t,0)**2
    return (pos(s)+pos(d),pos(-s)+pos(-d),pos(s)+pos(-d),pos(-s)+pos(d))

def sd(w):
    # Light minus shadow gives f(S) +/- f(D), with f(t)=t*abs(t).
    a,b,c,d=w
    p,q=a-b,c-d
    def root(twice):
        r=isqrt(abs(twice)//2)
        if r*r*2!=abs(twice):raise ValueError('not twice a signed square')
        return -r if twice<0 else r
    return root(p+q),root(p-q)

def candidates(w):
    s,d=sd(w)
    out=[]
    for c in T:
        if (s-c+d)%2:continue
        x=((s-c+d)//2,c,(s-c-d)//2)
        if all(t in T for t in x) and witness(x)==w:out.append(x)
    return sorted(out)

def decode(first,second):
    # Adjacent windows (a,b,c) and (b,c,d). Only the two observations are given.
    s0,d0=sd(first)
    s1,d1=sd(second)
    u,v=s0-d0,s1+d1
    if (2*v-u)%3 or (2*u-v)%3: raise ValueError('nonintegral')
    b,c=(2*v-u)//3,(2*u-v)//3
    x=(c+d0,b,c,b-d1)
    if (any(t not in T for t in x) or witness(x[:3])!=first or witness(x[1:])!=second):
        raise ValueError('incompatible')
    return x

def profile(groups):
    lengths=Counter(map(len,groups.values()))
    return dict(inputs=sum(k*v for k,v in lengths.items()),distinct=len(groups),
                unique_inputs=lengths[1],multiplicity=dict(sorted(lengths.items())))

def grouped(n,fn):
    g=defaultdict(list)
    for x in product(T,repeat=n):g[fn(x)].append(x)
    return g

def trace(x):
    # M_next = (M_old + W)/2, initially zero. Exact final numerator over 9*2^(n-2).
    m=(0,0,0,0)
    for j in range(len(x)-2):
        m=tuple(v+(w<<j) for v,w in zip(m,witness(x[j:j+3])))
    return m

def main():
    g=grouped(3,witness)
    check((len(g),sum(len(v)==1 for v in g.values()))==(23,19))
    for w,xs in g.items():
        check(candidates(w)==xs)
        for x in xs:
            l,c,r=x
            check(sd(w)==(sum(x),l-r))
            check(witness(x[::-1])==w[2:]+w[:2])
            check(witness(tuple(-v for v in x))==(w[1],w[0],w[3],w[2]))
            check([t for t in candidates(w) if (t[1]>0)==(c>0)]==[x])
    ties=[dict(numerators=w,sd=sd(w),windows=xs) for w,xs in g.items() if len(xs)>1]
    check(len(ties)==4 and all(set(x[1] for x in t['windows'])=={-1,1} for t in ties))
    check(sum(witness(a)==witness(b) for a,b in combinations(product(T,repeat=3),2))==4)
    single=dict(**profile(g),ties=ties,comparisons=351,with_center_positive_bit=27,
                channel_subsets={''.join(str(i+1) for i in ix):len({tuple(w[i] for i in ix) for w in g})
                    for k in range(1,5) for ix in combinations(range(4),k)})
    joined={}
    for j in (1,2,3):
        h=grouped(3+j,lambda x:(witness(x[:3]),witness(x[j:])))
        joined[str(j)]=profile(h)
        if j==1:
            check(len(h)==81)
            for key,xs in h.items():check(decode(*key)==xs[0])
    valid=invalid=0
    for w,z in product(g,repeat=2):
        matches=[x+(y[2],) for x,y in product(g[w],g[z]) if x[1:]==y[:2]]
        try:result=decode(w,z)
        except ValueError:
            check(not matches)
            invalid+=1
        else:
            check(matches==[result])
            valid+=1
    check((valid,invalid)==(81,448))
    averages={}
    for n in range(3,11):
        table=grouped(n,trace)
        averages[str(n)]=dict(**profile(table),denominator=9*2**(n-2))
        if n==5:
            averages[str(n)]['ties']=[dict(numerators=w,strings=xs) for w,xs in table.items() if len(xs)>1]
    check(averages['4']['distinct']==81 and averages['5']['distinct']==241)
    return dict(id='BITNET-007',single=single,by_stride=joined,adjacent_decoder=dict(accepted=valid,rejected=invalid),
                terminal_average=averages)

if __name__=='__main__':print(json.dumps(main(),indent=2))
