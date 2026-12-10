"""CONVERGENCE-026: exact fail-closed verifier for original HJC projection bundles.

Input JSON must be externally supplied and SHA-256 pinned. Never infer
matrices from summary statistics or replace missing originals with examples.
"""
import hashlib,json,sys
from fractions import Fraction
from pathlib import Path

class QualificationHold(ValueError):pass

def rank(rows,n):
    a=[[Fraction(x) for x in row] for row in rows]
    if any(len(row)!=n for row in a):raise QualificationHold("wrong column dimension")
    pivot_row=0
    for c in range(n):
        p=next((i for i in range(pivot_row,len(a)) if a[i][c]),None)
        if p is None:continue
        a[pivot_row],a[p]=a[p],a[pivot_row]
        d=a[pivot_row][c]
        a[pivot_row]=[x/d for x in a[pivot_row]]
        for i in range(len(a)):
            if i!=pivot_row and a[i][c]:
                d=a[i][c]
                a[i]=[x-d*y for x,y in zip(a[i],a[pivot_row])]
        pivot_row+=1
        if pivot_row==len(a):break
    return pivot_row

def matrix_parse(m,n):
    if type(m)!=list or len(m)!=n or any(type(row)!=list or len(row)!=n for row in m):
        raise QualificationHold("wrong projector shape")
    try:
        for row in m:
            for val in row:
                if type(val) is not str or not val or any(v in val.lower() for v in ("nan","inf","e")):
                    raise QualificationHold("matrix entries require exact rational strings")
        return [[Fraction(v) for v in row] for row in m]
    except QualificationHold:
        raise
    except (ValueError,ZeroDivisionError) as e:
        raise QualificationHold("nonrational projector entry") from e

def validate_projection(p,n,expected_rank):
    for i in range(n):
        for j in range(n):
            if p[i][j]!=p[j][i]:
                raise QualificationHold("non-symmetric projector")
            if sum(p[i][k]*p[k][j] for k in range(n))!=p[i][j]:
                raise QualificationHold("non-idempotent projector")
    r=rank(p,n)
    if r!=expected_rank:raise QualificationHold("wrong projector rank")
    return r

def qualify(bundle_path,pinned_sha,required_count=6,dimension=32,individual_rank=29):
    if any(type(v)!=int or v<1 for v in (required_count,dimension,individual_rank)):
        raise QualificationHold("invalid verifier parameters")
    if individual_rank>dimension:raise QualificationHold("rank exceeds dimension")
    if not isinstance(pinned_sha,str) or len(pinned_sha)!=64 or any(c not in "0123456789abcdef" for c in pinned_sha):
        raise QualificationHold("expected SHA-256 pin required")
    p=Path(bundle_path)
    if p.is_symlink() or not p.is_file():raise QualificationHold("original source bundle unavailable")
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=pinned_sha:
        raise QualificationHold("source bundle SHA-256 mismatch")
    try:bundle=json.loads(data)
    except (ValueError,UnicodeError) as e:raise QualificationHold("invalid original bundle JSON") from e
    if type(bundle)!=dict or set(bundle)!={"schema","source","projections"}:
        raise QualificationHold("invalid bundle schema")
    if bundle["schema"]!="convergence.original-projections/1":
        raise QualificationHold("unknown source schema")
    source=bundle["source"]
    if type(source)!=dict or set(source)!={"repository","artifact","commit","original_artifact_sha256"}:
        raise QualificationHold("missing original source provenance")
    if not all(type(v)==str and v for v in source.values()):
        raise QualificationHold("empty provenance field")
    if type(bundle["projections"])!=list or len(bundle["projections"])!=required_count:
        raise QualificationHold("original projection count mismatch")
    projections=[]
    for m in bundle["projections"]:
        projector=matrix_parse(m,dimension)
        validate_projection(projector,dimension,individual_rank)
        projections.append(projector)
    stacked=[row for p in projections for row in p]
    combined=rank(stacked,dimension)
    return {"status":"EXACT_BUNDLE_VERIFIED","source":source,
            "projectors":len(projections),"individual_rank":individual_rank,
            "dimension":dimension,"joint_rank":combined,
            "common_kernel_dimension":dimension-combined,
            "unique_reconstruction":combined==dimension,
            "bundle_sha256":pinned_sha}

def main(argv):
    if len(argv)!=3:
        print("HOLD: require bundle-path and trusted SHA-256",file=sys.stderr)
        return 2
    try:
        print(json.dumps(qualify(argv[1],argv[2]),sort_keys=True))
        return 0
    except (QualificationHold,OSError) as e:
        print("HOLD: "+str(e),file=sys.stderr)
        return 2
if __name__=="__main__":sys.exit(main(sys.argv))
