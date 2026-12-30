"""BITNET-002. Run with Python 3.9+ for the complete finite-domain audit.
Only the ground case has a specified resolved output here. The other
labels describe input patterns, not additional outputs of ROOT0.
"""
from itertools import product, combinations
from collections import defaultdict, Counter
import json

T = list(product((-1,0,1), repeat=3))
S, D = (1,1,1), (1,0,-1)
def dot(w,x):
    return sum(a*b for a,b in zip(w,x))

def label(x):
    l,c,r = x
    if x == (0,0,0):
        return 'ground'
    if c == 0 and l != 0 and r != 0:
        return 'between'
    return 'other'

def audit(read):
    groups = defaultdict(Counter)
    for x in T:
        groups[read(x)][label(x)] += 1
    return dict(distinct=len(groups), mixed=sum(len(g)>1 for g in groups.values()),
                best=sum(max(g.values()) for g in groups.values()))

def row(x):
    l,c,r = x
    s,d = dot(S,x),dot(D,x)
    q = s*s + d*d
    decoded = {0:'ground',4:'between'}.get(q,'other')
    if decoded != label(x) or (q%2==0) != (c==0):
        raise ValueError(x)
    return dict(x=x,S=s,D=d,Q=q,context=decoded,gate_emits_p1=(q==0))

def run():
    rows = list(map(row,T))
    baselines = {
        'sum':lambda x:sum(x),
        'sum_and_zero_count':lambda x:(sum(x),x.count(0)),
        'sum_and_center':lambda x:(sum(x),x[1]),
        'sum_and_outer_difference':lambda x:(sum(x),dot(D,x)),
        'sum_and_absolute_outer_difference':lambda x:(sum(x),abs(dot(D,x))),
        'squared_norm':lambda x:sum(x)**2+dot(D,x)**2,
        'both_reduced_modulo_three':lambda x:(sum(x)%3,dot(D,x)%3),
        'balanced_address':lambda x:dot((9,3,1),x)
    }
    one = [audit(lambda x:dot(w,x))['best'] for w in T]
    two = {(v,w):audit(lambda x:(dot(v,x),dot(w,x)))['best']
           for v,w in combinations(T,2)}
    perfect = [pair for pair,n in two.items() if n==27]
    partners = [w for w in T if w!=S and two[tuple(sorted([S,w]))]==27]
    ablations = {name:audit(f) for name,f in baselines.items()}
    # Isolate the effects of the two sign symmetries and the ROOT0 gate.
    for x in T:
        if label(x)!=label(x[::-1]) or label(x)!=label(tuple(-i for i in x)):
            raise ValueError('symmetry')
    for gate in (False, True):
        for r in rows:
            if (gate and r['Q']==0)!=(gate and r['x']==(0,0,0)):
                raise ValueError('gate')
    if (set(one)!={22} or len(two)!=351 or len(perfect)!=16 or
        set(partners)!={D,tuple(-v for v in D)} or
        ablations['squared_norm']['best']!=27):
        raise ValueError('enumeration')
    return dict(triwords=rows,gate_checks=len(T)*2,counts=Counter(map(label,T)),
                q_counts=Counter(r['Q'] for r in rows),ablations=ablations,
                one_projection_scores=Counter(one),two_projection_scores=Counter(two.values()),
                perfect_pairs=perfect,partners_of_sum=partners)

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
