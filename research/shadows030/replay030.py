"""CONVERGENCE-030 — independent frozen exact rank certificate replay.

Does NOT import certificate029, verifier026, or their elimination methods.
Historical HJC-125 data remains absent; synthetic fixtures are not originals.
"""
import hashlib,json,sys
from fractions import Fraction
from pathlib import Path

class Hold(ValueError): pass

def checked_bytes(path, trusted_sha, label, limit=8_000_000):
    if not isinstance(trusted_sha,str) or len(trusted_sha)!=64 or any(c not in '0123456789abcdef' for c in trusted_sha):
        raise Hold("030 missing trusted "+label+" digest")
    file=Path(path)
    if file.is_symlink() or not file.is_file():raise Hold("030 "+label+" unavailable")
    if file.stat().st_size>limit:raise Hold("030 "+label+" over size ceiling")
    content=file.read_bytes()
    if hashlib.sha256(content).hexdigest()!=trusted_sha:raise Hold("030 "+label+" digest mismatch")
    return content

def rational(v):
    if type(v)!=str or not v or len(v)>256 or any(c not in '0123456789+-/' for c in v):
        raise Hold("030 noncanonical rational text")
    try: q=Fraction(v)
    except (ValueError,ZeroDivisionError) as exc:raise Hold("030 invalid rational") from exc
    if str(q)!=v:raise Hold("030 noncanonical rational text")
    return q

def rank(rows,columns):
    """Independent row elimination on a COPY of all source rows."""
    a=[list(r) for r in rows]
    if any(len(row)!=columns for row in a):raise Hold("030 row dimension mismatch")
    pivot=0
    for col in range(columns):
        j=next((k for k in range(pivot,len(a)) if a[k][col]),None)
        if j is None:continue
        a[pivot],a[j]=a[j],a[pivot]
        d=a[pivot][col]
        for k in range(pivot+1,len(a)):
            if a[k][col]:
                f=a[k][col]/d
                for c in range(col,columns):
                    a[k][c]-=f*a[pivot][c]
        pivot+=1
        if pivot==len(a):break
    return pivot

def determinant_square(rows):
    """Different from producer's fraction-free Bareiss: Fraction LU."""
    size=len(rows)
    if not size or any(len(row)!=size for row in rows):raise Hold("030 invalid minor shape")
    a=[list(row) for row in rows]
    result=Fraction(1)
    for i in range(size):
        j=next((k for k in range(i,size) if a[k][i]),None)
        if j is None:return Fraction(0)
        if j!=i:a[i],a[j]=a[j],a[i];result=-result
        pivot=a[i][i];result*=pivot
        for r in range(i+1,size):
            factor=a[r][i]/pivot
            for c in range(i+1,size):
                a[r][c]-=factor*a[i][c]
            a[r][i]=Fraction(0)
    return result

def load_source(content,count,dim,individual_rank):
    try:bundle=json.loads(content)
    except (ValueError,UnicodeError) as exc:raise Hold("030 malformed source JSON") from exc
    if type(bundle)!=dict or set(bundle)!={'schema','source','projections'} or bundle['schema']!='convergence.original-projections/1':
        raise Hold("030 wrong source schema")
    prov=bundle['source']
    if type(prov)!=dict or set(prov)!={'repository','artifact','commit','original_artifact_sha256'} or any(type(v)!=str or not v for v in prov.values()):
        raise Hold("030 source provenance absent")
    matrices=bundle['projections']
    if type(matrices)!=list or len(matrices)!=count:raise Hold("030 wrong projection count")
    rows=[]
    for mat in matrices:
        if type(mat)!=list or len(mat)!=dim or any(type(r)!=list or len(r)!=dim for r in mat):
            raise Hold("030 projection shape mismatch")
        parsed=[[rational(x) for x in r] for r in mat]
        for i in range(dim):
            for j in range(dim):
                if parsed[i][j]!=parsed[j][i]:raise Hold("030 symmetry rejected")
                if sum(parsed[i][k]*parsed[k][j] for k in range(dim))!=parsed[i][j]:
                    raise Hold("030 idempotence rejected")
        if rank(parsed,dim)!=individual_rank:raise Hold("030 individual rank rejected")
        rows.extend(parsed)
    return rows,prov

def replay(bundle_path,bundle_pin,certificate_path,certificate_pin,count=6,dim=32,individual_rank=29):
    if any(type(i)!=int or i<1 for i in (count,dim,individual_rank)) or individual_rank>dim:
        raise Hold("030 invalid matrix specification")
    source_bytes=checked_bytes(bundle_path,bundle_pin,"source")
    certificate_bytes=checked_bytes(certificate_path,certificate_pin,"certificate")
    rows,provenance=load_source(source_bytes,count,dim,individual_rank)
    try:document=json.loads(certificate_bytes)
    except (ValueError,UnicodeError) as exc:raise Hold("030 malformed certificate JSON") from exc
    if type(document)!=dict or set(document)!={'joint_rank','common_kernel_dimension','unique_reconstruction','certificate','source','bundle_sha256'}:
        raise Hold("030 certificate schema mismatch")
    if document['source']!=provenance or document['bundle_sha256']!=bundle_pin:
        raise Hold("030 certificate source binding mismatch")
    actual=rank(rows,dim)
    if (type(document['joint_rank'])!=int or document['joint_rank']!=actual or
        type(document['common_kernel_dimension'])!=int or document['common_kernel_dimension']!=dim-actual or
        type(document['unique_reconstruction'])!=bool or document['unique_reconstruction']!=(actual==dim)):
        raise Hold("030 certificate rank claim mismatch")
    witness=document['certificate']
    if type(witness)!=dict:raise Hold("030 witness invalid")
    if actual==dim:
        if set(witness)!={'kind','row_indices','determinant'} or witness['kind']!='full-rank-minor':
            raise Hold("030 full rank witness missing")
        indices=witness['row_indices']
        if type(indices)!=list or len(indices)!=dim or any(type(v)!=int or v<0 or v>=len(rows) for v in indices) or len(set(indices))!=dim:
            raise Hold("030 minor index substitution")
        determinant=determinant_square([rows[i] for i in indices])
        if not determinant or determinant!=rational(witness['determinant']):
            raise Hold("030 determinant substitution")
    else:
        if set(witness)!={'kind','vector'} or witness['kind']!='nullspace-witness':
            raise Hold("030 kernel witness missing")
        vector=witness['vector']
        if type(vector)!=list or len(vector)!=dim:raise Hold("030 null vector shape")
        v=[rational(x) for x in vector]
        if not any(v) or any(sum(a*b for a,b in zip(row,v)) for row in rows):
            raise Hold("030 kernel vector substitution")
        # A SINGLE nullvector proves non-injectivity, NOT exact deficiency.
        # The separately implemented full source-row elimination above
        # establishes the claimed exact dimension dim - rank(rows).
    return {'status':'INDEPENDENT_EXACT_FIXTURE_REPLAY',
            'bundle_sha256':bundle_pin,'certificate_sha256':certificate_pin,
            'joint_rank':actual,'common_kernel_dimension':dim-actual,
            'unique_reconstruction':actual==dim,
            'original_HJC125_certified':False}

def main(argv):
    if len(argv)!=5:
        print("HOLD: source.json source_sha cert.json cert_sha",file=sys.stderr);return 2
    try:
        print(json.dumps(replay(*argv[1:]),sort_keys=True))
        return 0
    except (Hold,OSError,TypeError,KeyError) as exc:
        print("HOLD: "+str(exc),file=sys.stderr);return 2

if __name__=='__main__':sys.exit(main(sys.argv))
