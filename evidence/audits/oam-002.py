#!/usr/bin/env python3
"""Run python oam-002.py /path/to/parent with sibling Git clones stoicheion,
quanta, geometria and ud0. Alternatively pass the pinned World V HTML as
a second argument in place of cloning ud0. Requires SymPy and Node.js. Writes JSON to stdout.
Reads committed files, never the working trees. Executes only pinned QG-025 and World V JS.
"""
import ast, json, subprocess, sys
from pathlib import Path
from fractions import Fraction
from itertools import product
import sympy as s
from sympy.matrices.normalforms import smith_normal_form

root = Path(sys.argv[1])
def source(repo, rev, path, blob):
    cmd = ['git','-C',str(root/repo)]
    name = rev+':'+path
    assert subprocess.check_output(cmd+['rev-parse',name]).decode().strip()==blob
    return subprocess.check_output(cmd+['show',name]).decode()

def inputs(code):
    fields = {}
    for node in ast.parse(code).body:
        if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name):
            key=node.targets[0].id
            if key in ('F','H'):
                fields[key]=s.Matrix([[int(x) for x in row] for row in ast.literal_eval(node.value.args[0])])
    return fields['F'],fields['H']

if not __debug__: raise RuntimeError('Enable Python assertions')
F,H=inputs(source('stoicheion','bfcf73cb165809e8edcd14f996d3296dcfd2c630',
  'research/rqt/rqt242_mod4_audit.py','11d4d1102ec450fd9bfba869ee9be261dc0490a4'))
assert (F,H)==inputs(source('quanta','aee97221b2b858fd31cedddf9538c1735bccab9f',
  'research/rqt330-authentic-frozen-preflight.py','f6f45fa110088d79ab0a38a40004822527703489'))
I=s.eye(4)
assert H.det()==1 and H+H.T==-F and F==F.T
D=I+H.inv()*F
assert D.T*F*D==F and D.det()==1
def smith(A):
    return [abs(int(x)) for x in smith_normal_form(A,domain=s.ZZ).diagonal() if x]
def inertia(A):
    _,B=A.LDLdecomposition(hermitian=False)
    return [sum(int(s.sign(x))==t for x in B.diagonal()) for t in (1,-1)]
diag=s.diag(*smith(F))
assert smith(F)==smith(D-I)==smith(diag)
assert inertia(F)==[1,3] and inertia(diag)==[4,0]
tests=[]
for k in range(1,7):
    T=D**k-I
    c=smith(T)
    assert T.rank()==len(c)==4
    v=[(x&-x).bit_length()-1 for x in c]
    # Cross-check the binary rank by explicitly enumerating the image.
    n=len({tuple(int(t)%2 for t in T*s.Matrix(x)) for x in product(range(2),repeat=4)})
    assert n==2**v.count(0)
    # Paper I, local:matrix. Report exact exponentiated prices for unit
    # distance, p=2, lambda=1. Divide out common powers for the gap.
    q=sum(Fraction(1,2**e) for e in v)
    primitive=q*2**min(v)
    tests.append(dict(k=k,rank_Q=4,rank_mod2=v.count(0),v2=v,exp_H=4,exp_P=str(q),
                      exp_P_primitive=str(primitive),exp_gap=str(4/primitive)))
assert [r['v2'] for r in tests]==[[0,0,1,1],[0,0,3,3],[1,1,3,3],[0,0,4,4],[0,0,1,1],[3,3,4,4]]
assert [r['exp_P'] for r in tests[:3]]==['3','9/4','5/4']

# GA-028R supplies the allowed form. These examples are new controls.
source('geometria','575c30c300ab489fec22d1bbdf709075455a1304',
       'chapters/28-noble-tensor.md','e1086124ab7c6fb22bf0bd12c1be79fe42a7ec3b')
A=s.diag(1,1,-2)
assert A.trace()==0 and smith(A)==smith(-A) and A.det()!=(-A).det()

# Interpret the 27 QUANTA locations as sites for ONE shared label.
source('quanta','6810a5962caf4901aded5ed232f31580991d65e3',
       'research/RQT-319-FAIR-NESTED-TENSOR.md','5e2a4e68c546da1ff57eedd4be3ce7564d70110b')
sites=list(product((-1,0,1),repeat=3))
corners=list(product((-1,1),repeat=3))
# Explicit nonnegative interpolation of every site by the corners.
for x in sites:
    weights=[s.prod([s.Rational(1+u*v,2) for u,v in zip(x,y)]) for y in corners]
    assert min(weights)>=0 and sum(weights)==1
    assert [sum(w*y[j] for w,y in zip(weights,corners)) for j in range(3)]==list(x)
# Gaussian support function sum |g_i|. E |g_i| = sqrt(2/pi).
width=s.simplify(s.sqrt(2*s.pi)*3*s.sqrt(2/s.pi))
assert width==6

js=source('quanta','4cf60dff3baa68647bc128b96d4e3fe16ae279f5',
          'language/sexagesimal-ring.mjs','2556e695f5fb24b4f4b46ec7895f40be25bfdabb')
rows=json.loads(subprocess.check_output(['node','--input-type=module'],input=(js+'''
console.log(JSON.stringify(stationRing().map(({station:n,quad,local})=>
 [QUAD_NAMES.indexOf(quad),local,...[0,1,2,3,4].map(k=>phaseStation(n,k))])))''').encode()))
assert len(rows)==60
for n,row in enumerate(rows):
    assert row==[*divmod(n,15),*[(n+15*k)%60 for k in range(5)]]
groups={1:[],2:[]}
for k in range(60):
    # Extension to one-station shifts. All maps permute 60 basis vectors.
    perm=[(n+k)%60 for n in range(60)]
    assert sorted(perm)==list(range(60))
    # Realign P[(q,r),(Q,R)] as B[(q,Q),(r,R)].
    B=s.zeros(16,225)
    for n,m in enumerate(perm):
        q,r=rows[n][:2]
        Q,R=rows[m][:2]
        B[4*q+Q,15*r+R]=1
    rank=B.rank()
    assert rank==(1 if k%15==0 else 2)
    groups[rank].append(k)
# World V, actual 3600-state map. Each output column is either zero or
# disjoint from the others. Selecting one preimage per output gives an
# identity minor, so all nonzero Smith coefficients are units.
if len(sys.argv)>2:
    from hashlib import sha1
    data=Path(sys.argv[2]).read_bytes()
    assert sha1(b'blob %d\0'%len(data)+data).hexdigest()=='15ddf0649be16f98770bda384eb0650084e45feb'
    page=data.decode()
else:
    page=source('ud0','a20282f00f2176815916e3bb48e7e80dccbf9ae7',
        'world5/the-ternary-fulcrum.html','15ddf0649be16f98770bda384eb0650084e45feb')
lines=page.splitlines()
program='\n'.join([lines[325],*lines[333:346],*lines[478:498]])+'''
for (let k=1;k<=16;k++) {
 const rows=Array.from({length:3600},(_,n)=>qRoute(n,k));
 console.log(JSON.stringify(rows.map(r=>[r.t,r.next])));
}'''
maps=subprocess.check_output(['node'],input=program.encode()).splitlines()
assert len(maps)==16
sweep=[]
for k,chunk in enumerate(maps,1):
    obs=json.loads(chunk)
    assert len(obs)==3600
    assert all(t in (-1,0,1) and dest==(n+t)%3600 for n,(t,dest) in enumerate(obs))
    assert [n for n,(t,_) in enumerate(obs) if not t]==list(range(0,3600,30))
    original=[dest for t,dest in obs]
    ranks=[len(set(original))]
    for step in [1,-1]:
        changed=[dest if t else (n+step)%3600 for n,(t,dest) in enumerate(obs)]
        assert sum(a!=b for a,b in zip(changed,original))==120
        ranks.append(len(set(changed)))
    assert ranks[1]==ranks[2]
    sweep.append(dict(step=k,hold=ranks[0],force_plus=ranks[1],force_minus=ranks[2]))
delta=[r['hold']-r['force_plus'] for r in sweep]
assert [delta.count(t) for t in (0,60,-60)]==[11,3,2]
print(json.dumps(dict(world_v=sweep,id='OAM-002',same_F_H=True,smith_F_and_D_minus_I=smith(F),
    inertia_positive_negative=[inertia(F),inertia(diag)],unit_distance_p2_lambda1=tests,
    GA028_determinants=[int(A.det()),int((-A).det())],cube_width=int(width),
    ring={'input_output_rank':60,'rank_one_shifts':groups[1],'rank_two_count':len(groups[2])}),indent=2))
