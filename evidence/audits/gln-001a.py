"""GLN-001A. Python 3.11+, standard library. Run python gln-001a.py /path/to/gln
against a local clone with both commits. Reads Git objects only, never runs Lean.
Prints deterministic JSON. Does not request network access or change the checkout.
"""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib, sys,json,re,subprocess,tomllib
SRC="2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474"
HEAD="9924a353b78b2920c20fdf585ae0e302d6206451"
TREE="0a52ca90451ff40e1a237eeb4a4ab5fe500da6d0"
HEADTREE="67b01c7c25b2ab0d38bded4db7c131a31dd541ce"
GF="GaussianModel/Foundations/"
COV="Results/AllFields/Covers/"
AF="Results/Clauses/AutomorphicForms/"
WRAP=["Results/"+n+".lean" for n in ("All","Main","Definitions","Beyond")]
EXTRAS=["GaussianModel/Foundations/PlanarCrossing/Defs.lean","GaussianModel/Foundations/CodesAndCurves/CodesGiveCurves.lean","GaussianModel/Foundations/Orbits/Theorems.lean","AutomorphicForms/GeneralLinear/NumberFields/Statements/Complements/Theorem.lean"]
def require(test,what):
    if not test: raise ValueError(what)
def tree_id(files):
    dirs=defaultdict(list)
    for p,(size,h) in files.items():
        base,_,name=p.rpartition('/')
        dirs[base].append((name,'100644',h))
    parents={'/'.join(p.split('/')[:i]) for p in files for i in range(len(p.split('/')))}
    for d in sorted(parents,key=len,reverse=True):
        entries=sorted(dirs[d],key=lambda t:(t[0]+('/' if t[1]=='40000' else '')).encode())
        data=b''.join((m+' '+k+'\0').encode()+bytes.fromhex(h) for k,m,h in entries)
        sha=hashlib.sha1(b'tree %d\0'%len(data)+data).hexdigest()
        if not d:return sha,len(parents)-1
        up,_,last=d.rpartition('/')
        dirs[up].append((last,'40000',sha))
def audit(files,readme,reader):
    h,dirs=tree_id(files)
    require(h==TREE and tree_id(dict(files,**{"README.md":readme}))[0]==HEADTREE,"Git trees")
    cache={}
    def read(p):
        if p not in cache:
            data=reader(p)
            require((len(data),hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest())==tuple(files[p]),p)
            cache[p]=data.decode()
        return cache[p]
    paths=[p for p in files if '/' in p]
    require(all(p.endswith('.lean') for p in paths),'non-Lean nested file')
    lake=tomllib.loads(read('lakefile.toml'))
    targets={lib['name']:lib['globs'][0].replace('.','/')+'.lean' for lib in lake['lean_lib'] if lib['name'] in lake['defaultTargets']}
    def imports(p):
        return [n.replace('.','/')+'.lean' for n in re.findall(r'^import (\S+)',read(p),re.M)]
    direct={p:imports(p) for p in WRAP}
    first=set(sum(direct.values(),[]))
    groups=[GF+t+'/' for t in ('Cube','Theta','Hecke','Assembly','ChargedBits','CostComplexityMeasures')]+[COV,AF+'CuspFormCorrespondence/',AF+'LanglandsParameters/','Results/Clauses/LFunctions/GrandRiemannHypothesis/']
    sample=set(WRAP+EXTRAS+list(targets.values()))|first|{p for p in paths if p.startswith(tuple(groups)) or (p.startswith(GF) and p.endswith('/Main.lean'))}
    edges=[(p,q) for p in sorted(sample) for q in imports(p) if q in files]
    token=re.compile(r'\b(?:sorry|admit|sorryAx)\b|^\s*(?:axiom|unsafe|#eval)\s',re.M)
    markers={p:len(token.findall(read(p))) for p in sorted(sample) if token.search(read(p))}
    terms=['Jane','Icarium','Patricia','Toph','0root','DavidWise','I13','I-13','EVE','QUANTA']
    match=re.compile(r'(?<!\w)(?:'+ '|'.join(map(re.escape,terms))+r')(?!\w)',re.I)
    duplicate=Counter(h for p,(n,h) in files.items() if '/' in p)
    by=defaultdict(Counter)
    for p in paths:
        a,b,*tail=p.split('/')
        by[a][b if tail else '(direct files)']+=1
    inventory=[dict(name=a,count=sum(d.values()),size=sum(files[p][0] for p in paths if p.startswith(a+'/')),branches=dict(d.most_common())) for a,d in sorted(by.items(),key=lambda t:-sum(t[1].values()))]
    challenge=read('Challenge.lean')
    decls={s.split()[1]:i for i,s in enumerate(challenge.splitlines(),1) if i>=37619 and s.startswith('theorem ')}
    results=[dict(name=s.split()[1],file=p,line=i,challenge=decls[s.split()[1]]) for p in WRAP for i,s in enumerate(read(p).splitlines(),1) if s.startswith('theorem ')]
    require(len(results)==len(decls)==29,'wrapper count')
    cross=read(GF+'PlanarCrossing/Defs.lean')
    require('if x 0 = x 2 ∧ x 1 = x 3 then 1 else 0' in cross,'predicate')
    accepted=[i for i in range(16) if (i>>2)==(i&3)]
    pairs=[16*a+b for a in accepted for b in accepted]
    require(len(set(pairs))==16 and sum(i//16==i%16 for i in pairs)==4,'packed count')
    return dict(source_commit=SRC,head=HEAD,source_tree=TREE,readme_tree=HEADTREE,source_files=len(files),
        source_bytes=sum(x[0] for x in files.values()),nested_directories=dirs,modules=len(paths),unique_module_blobs=len(duplicate),
        duplicate_groups=sorted([v for v in duplicate.values() if v>1],reverse=True),
        root_files=sorted(set(files)-set(paths)),inventory=inventory,default_targets=targets,results=results,
        direct_counts={p:len(a) for p,a in direct.items()},distinct_first_imports=len(first),
        module_sample=len(sample),sample_lines=sum(len(read(p).splitlines()) for p in sample),
        sample_internal_import_edges=len(edges),distinct_internal_destinations=len({q for p,q in edges}),
        inspected_subtrees={g:sum(p.startswith(g) for p in paths) for g in groups},
        lexical_flags=markers,terms=terms,path_hits=sorted(p for p in paths if match.search(p)),
        sample_hits=sorted(p for p in sample if match.search(read(p))),
        binary_crossing=accepted,illustrative_packed_pairs=pairs)
def main(repo):
    def git(*args): return subprocess.check_output(['git','--no-replace-objects','-C',repo,*args])
    files={}
    for row in git('ls-tree','-rlz',SRC).split(b'\0'):
        if not row:continue
        fields,p=row.decode().split('\t',1)
        mode,kind,h,n=fields.split()
        require(mode=='100644' and kind=='blob',p)
        files[p]=(int(n),h)
    readme=git('ls-tree','-l',HEAD,'README.md').decode().split()
    require(git('rev-parse',HEAD+'^{tree}').decode().strip()==HEADTREE,'head tree')
    print(json.dumps(audit(files,(int(readme[3]),readme[2]),lambda p:git('cat-file','blob',SRC+':'+p)),indent=2,ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1])
