"""CONVERGENCE-025: exact joint projections and CRT reconstruction.

Synthetic test matrices only; not a replay of HJC-125's original matrices.
"""
from fractions import Fraction as F
from math import gcd

def rank(matrix):
    a=[[F(v) for v in row] for row in matrix]
    if not a:return 0
    n=len(a[0])
    if any(len(row)!=n for row in a):raise ValueError("ragged matrix")
    k=0
    for col in range(n):
        pivot=next((r for r in range(k,len(a)) if a[r][col]),None)
        if pivot is None:continue
        a[k],a[pivot]=a[pivot],a[k]
        d=a[k][col];a[k]=[v/d for v in a[k]]
        for r in range(len(a)):
            if r!=k and a[r][col]:
                f=a[r][col];a[r]=[v-f*w for v,w in zip(a[r],a[k])]
        k+=1
        if k==len(a):break
    return k

def projection(n,discard):
    if not 0<=discard<n:raise ValueError("invalid discard")
    return [[F(i==j and i!=discard) for j in range(n)] for i in range(n)]

def apply(p,x):
    return tuple(sum(a*F(b) for a,b in zip(row,x)) for row in p)

def joint_rank(projectors):
    if not projectors:raise ValueError("nonempty maps required")
    n=len(projectors[0])
    if any(len(p)!=n or any(len(row)!=n for row in p) for p in projectors):
        raise ValueError("incompatible projector dimensions")
    return rank([row for p in projectors for row in p])

def crt(residues,moduli):
    if not residues or len(residues)!=len(moduli):
        raise ValueError("nonempty equal-length inputs required")
    m=moduli[0]
    if m<1:raise ValueError("invalid modulus")
    a=residues[0]%m
    for b,n in zip(residues[1:],moduli[1:]):
        if n<1 or gcd(m,n)!=1:raise ValueError("moduli must be pairwise coprime")
        k=((b-a)*pow(m,-1,n))%n
        a=(a+m*k)%(m*n);m*=n
    return a,m

def bounded_lifts(residue,modulus,lo,hi):
    if modulus<1 or lo>hi:raise ValueError("invalid bounds")
    return list(range(lo+(residue-lo)%modulus,hi+1,modulus))
