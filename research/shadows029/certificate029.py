"""CONVERGENCE-029 exact joint-rank certificate, no HJC matrices invented."""
import hashlib,json,sys
from fractions import Fraction as F
from pathlib import Path
class Hold(ValueError):pass
def fraction(s):
    if type(s)!=str or not s or len(s)>256 or any(c not in "0123456789+-/" for c in s):
        raise Hold("noncanonical exact rational")
    try:v=F(s)
    except (ValueError,ZeroDivisionError) as e:raise Hold("invalid rational") from e
    if str(v)!=s:raise Hold("noncanonical exact rational")
    return v
def elimination(rows):
    if not rows:raise Hold("empty matrix")
    n=len(rows[0]);a=[list(row) for row in rows];ids=list(range(len(a)))
    selected=[];cols=[];k=0
    for c in range(n):
        i=next((r for r in range(k,len(a)) if a[r][c]),None)
        if i is None:continue
        a[i],a[k]=a[k],a[i];ids[i],ids[k]=ids[k],ids[i]
        d=a[k][c];a[k]=[v/d for v in a[k]]
        for j in range(len(a)):
            if j!=k and a[j][c]:
                d=a[j][c];a[j]=[v-d*w for v,w in zip(a[j],a[k])]
        selected.append(ids[k]);cols.append(c);k+=1
        if k==len(a):break
    return selected,a[:k],cols
def determinant(rows):
    import math
    n=len(rows)
    if not n or any(len(r)!=n for r in rows):raise Hold("determinant requires square")
    scale=1;a=[]
    for row in rows:
        den=math.lcm(*(x.denominator for x in row));scale*=den
        a.append([int(x*den) for x in row])
    if n==1:return F(a[0][0],scale)
    previous=1;sign=1
    for k in range(n-1):
        p=next((i for i in range(k,n) if a[i][k]),None)
        if p is None:return F(0)
        if p!=k:a[k],a[p]=a[p],a[k];sign=-sign
        d=a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                z=a[i][j]*d-a[i][k]*a[k][j]
                if z%previous:raise Hold("nonintegral Bareiss step")
                a[i][j]=z//previous
        for i in range(k+1,n):a[i][k]=0
        previous=d
    return F(sign*a[-1][-1],scale)
def read_bundle(path,pinned_sha,count=6,dim=32,individual_rank=29):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise Hold("original matrix bundle unavailable")
    if type(pinned_sha)!=str or len(pinned_sha)!=64 or any(c not in "0123456789abcdef" for c in pinned_sha):
        raise Hold("trusted bundle SHA256 missing")
    b=p.read_bytes()
    if len(b)>5_000_000 or hashlib.sha256(b).hexdigest()!=pinned_sha:
        raise Hold("original matrix bundle hash mismatch")
    try:o=json.loads(b)
    except (ValueError,UnicodeError) as e:raise Hold("malformed bundle JSON") from e
    if type(o)!=dict or set(o)!={"schema","source","projections"} or o["schema"]!="convergence.original-projections/1":
        raise Hold("invalid matrix bundle schema")
    if type(o["source"])!=dict or set(o["source"])!={"repository","artifact","commit","original_artifact_sha256"} or not all(type(x)==str and x for x in o["source"].values()):
        raise Hold("missing source provenance")
    mats=o["projections"]
    if type(mats)!=list or len(mats)!=count:raise Hold("wrong projector count")
    stacked=[]
    for m in mats:
        if type(m)!=list or len(m)!=dim or any(type(row)!=list or len(row)!=dim for row in m):
            raise Hold("wrong projector dimension")
        p=[[fraction(x) for x in row] for row in m]
        if any(p[i][j]!=p[j][i] for i in range(dim) for j in range(dim)):
            raise Hold("non-symmetric projector")
        if any(sum(p[i][k]*p[k][j] for k in range(dim))!=p[i][j] for i in range(dim) for j in range(dim)):
            raise Hold("non-idempotent projector")
        if len(elimination(p)[0])!=individual_rank:raise Hold("wrong individual projector rank")
        stacked.extend(p)
    return stacked,o["source"]
def certify(rows):
    ids,rref,cols=elimination(rows);n=len(rows[0]);r=len(ids)
    if r==n:
        d=determinant([rows[i] for i in ids])
        if not d:raise Hold("zero witness determinant")
        cert={"kind":"full-rank-minor","row_indices":ids,"determinant":str(d)}
    else:
        free=next(j for j in range(n) if j not in cols)
        v=[F(0)]*n;v[free]=F(1)
        for i,col in enumerate(cols):v[col]=-rref[i][free]
        if not any(v) or any(sum(a*b for a,b in zip(row,v)) for row in rows):
            raise Hold("invalid computed kernel")
        cert={"kind":"nullspace-witness","vector":[str(x) for x in v]}
    return {"joint_rank":r,"common_kernel_dimension":n-r,"unique_reconstruction":r==n,"certificate":cert}
def check(rows,output):
    cert=output["certificate"];n=len(rows[0])
    if cert["kind"]=="full-rank-minor":
        ids=cert["row_indices"]
        if len(ids)!=n or len(set(ids))!=n or any(type(i)!=int or i<0 or i>=len(rows) for i in ids):
            raise Hold("invalid selected row indices")
        d=determinant([rows[i] for i in ids])
        if d==0 or d!=fraction(cert["determinant"]):
            raise Hold("witness determinant invalid")
    elif cert["kind"]=="nullspace-witness":
        v=[fraction(x) for x in cert["vector"]]
        if len(v)!=n or not any(v) or any(sum(a*b for a,b in zip(row,v)) for row in rows):
            raise Hold("nullspace witness invalid")
    else:raise Hold("unknown witness type")
    return True
if __name__=="__main__":
    try:
        if len(sys.argv)!=3:raise Hold("usage: certificate029.py BUNDLE.json TRUSTED_SHA256")
        rows,source=read_bundle(sys.argv[1],sys.argv[2])
        result=certify(rows);check(rows,result)
        result.update(status="BUNDLE_EXACT_RANK_CERTIFICATE",source=source,
                      bundle_sha256=sys.argv[2],historical_originality="NOT_INFERRED_FROM_JSON")
        print(json.dumps(result,sort_keys=True,indent=2))
    except (Hold,OSError,TypeError,KeyError) as e:
        print("HOLD: "+str(e),file=sys.stderr);sys.exit(2)
