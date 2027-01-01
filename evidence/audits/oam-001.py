"""Read-only audit. Python 3.11+, PyYAML, git.
python oam-001.py /path/to/openai-math [path/to/gln OR gln-inventory.json]
Reads pinned Git objects. No fetching, builds or project scripts.
"""
import sys,subprocess as sp,re,json,collections as co,hashlib
from pathlib import Path
import yaml
H='a2bbc6fd79ca59f967fa6599169d1e688ca75185'
G='2e2c0bfdd88ec0fd0bc137d3b503558aeb2d7474'
T='0a52ca90451ff40e1a237eeb4a4ab5fe500da6d0'
def cmd(*args,repo=sys.argv[1]):
 return ['git','--no-replace-objects','-C',repo,*args]
def g(*args,**kw):return sp.check_output(cmd(*args,**kw)).decode().strip()
def read(p,h=H):return g('show',h+':'+p)
def tree(h,repo=sys.argv[1]):
 return {s.split('\t',1)[1]:s.split('\t',1)[0].split()[2] for s in g('ls-tree','-rz',h,repo=repo).split('\0') if s}
def gln(repo):
 if Path(repo).is_dir():
  assert g('rev-parse',G+'^{tree}',repo=repo)==T
  return tree(G,repo)
 files={p:h for p,(_,h) in json.loads(Path(repo).read_text()).items()}
 dirs=co.defaultdict(list)
 for p,h in files.items():
  d,_,name=p.rpartition('/');dirs[d].append((name,'100644',h))
 for d in sorted({'/'.join(p.split('/')[:i]) for p in files for i in range(len(p.split('/')))},key=len,reverse=True):
  a=sorted(dirs[d],key=lambda t:(t[0]+('/' if t[1]=='40000' else '')).encode())
  data=b''.join((m+' '+k+'\0').encode()+bytes.fromhex(h) for k,m,h in a)
  sha=hashlib.sha1(b'tree %d\0'%len(data)+data).hexdigest()
  if not d:
   assert sha==T
   return files
  up,_,name=d.rpartition('/');dirs[up].append((name,'40000',sha))
P=g('rev-parse',H+'^1')
old=tree(P);new=tree(H)
out=dict(head=H,parent=P,tree=g('rev-parse',H+'^{tree}'),commits=int(g('rev-list','--count',H)),toolchain=read('lean/lean-toolchain'))
def census(inv):
 c=co.Counter(p.split('/')[0] for p in inv)
 return dict(files=len(inv),lean=sum(p.endswith('.lean') for p in inv),pdf=sum(p.endswith('.pdf') for p in inv),paper_pdf=sum(p.endswith('/paper.pdf') for p in inv),top=dict(c.most_common(10)))
out['before']=census(old);out['after']=census(new)
added={p:h for p,h in new.items() if p not in old}
modified=[p for p in new if p in old and old[p]!=new[p]]
out['added']=census(added);out['modified']=len(modified);out['deleted']=len(old.keys()-new.keys())
if len(sys.argv)>2:
 prev=gln(sys.argv[2]);ph={h for p,h in prev.items() if p.endswith('.lean')}
 overlap=[p for p,h in new.items() if p.endswith('.lean') and h in ph]
 out['GLN']=dict(commit=G,tree=T,files=len(prev),lean=sum(p.endswith('.lean') for p in prev),distinctLean=len(ph),exactMatches=len(overlap),example=overlap[:8])
print('trees ready',file=sys.stderr)
def tally(files):
 c=co.Counter()
 for p in files:
  if not p.endswith('.lean'):continue
  c['files']+=1;c['lines']+=counts[files[p]][0];c['bytes']+=counts[files[p]][1]
 return dict(c)
imports={}; counts={}; paths=co.defaultdict(list)
for inv in [new,old]:
 for p,h in inv.items():
  if p.endswith('.lean'):paths[h].append(p)
groups=co.defaultdict(co.Counter); hits=co.defaultdict(list)
tokens=re.compile(rb'(?<![A-Za-z0-9_])(?:sorryAx|sorry|admit|axiom|native_decide|unsafe|0root|DavidWise01|constantterm/gln|I-13|Icarium|QUANTA)(?![A-Za-z0-9_])',re.I)
# Stage requests on disk to avoid pipe deadlock when walking large histories.
import tempfile
with tempfile.TemporaryFile() as inputfile:
 for sha in paths:inputfile.write(sha.encode()+b'\n')
 inputfile.seek(0)
 with sp.Popen(cmd('cat-file','--batch'),stdin=inputfile,stdout=sp.PIPE) as proc:
  for sha,pp in paths.items():
   h,t,size=proc.stdout.readline().split();assert h.decode()==sha and t==b'blob'
   data=proc.stdout.read(int(size));assert len(data)==int(size) and proc.stdout.read(1)==b'\n'
   lines=data.count(b'\n')+int(bool(data) and not data.endswith(b'\n'))
   counts[sha]=(lines,len(data))
   active=[p for p in set(pp) if new.get(p)==sha]
   if not active:continue
   if b'import OAI.' in data:
    adjacent=['lean/'+n.decode().replace('.','/')+'.lean' for n in re.findall(rb'^(?:public |private |meta )*import (OAI\.[^\s]+)',data,re.M)]
    for path in active:imports[path]=adjacent
   grp='challenge' if sorted(active)[0].startswith('lean/ComparatorChallenges/') else 'library' if sorted(active)[0].startswith('lean/OAI/') else 'other'
   for key,x in [('lines',lines),('files',1),('LF',data.count(b'\n'))]:groups[grp][key]+=x*len(active)
   low=data.lower()
   if any(w in low for w in [b'sorry',b'admit',b'axiom',b'native_decide',b'unsafe',b'0root',b'davidwise01',b'constantterm/gln',b'i-13',b'icarium',b'quanta']):
    for key,k in co.Counter(w.decode().lower() for w in tokens.findall(data)).items():
     groups[grp][key]+=k*len(active)
     hits[key].extend(active)
  assert proc.wait()==0
out['lean']={'before':tally(old),'after':tally(new),'added_files_only':tally(added),'by_path':groups,'raw_markers':{k:{'paths':len(v),'examples':sorted(v)[:4]} for k,v in hits.items()}}
out['lean']['net_lines']=out['lean']['after']['lines']-out['lean']['before']['lines']
print(json.dumps(out['lean']),file=sys.stderr)
# Git reports added and removed lines, with binary files excluded.
def numstat():
 totals=co.defaultdict(lambda:[0,0,0]);changed=0
 for line in g('diff','--numstat','-M',P,H).splitlines():
  a,b,p=line.split('\t',2);changed+=1
  for key in ('all',Path(p).suffix or 'no_suffix'):
   x=totals[key];x[0]+=int(a) if a!='-' else 0;x[1]+=int(b) if b!='-' else 0;x[2]+=1
 return dict(order=['added','removed','changed_paths'],totals=dict(totals))
out['diff']=numstat()
assert out['lean']['net_lines']==out['diff']['totals']['.lean'][0]-out['diff']['totals']['.lean'][1]
def catalogue(h):
 cat=yaml.safe_load(read('lean/formalization.yaml',h))
 rows=cat['status']['main_results']
 return dict(sources=len(cat['sources']),rows=len(rows),configured=sum('comparator_config' in r for r in rows),scope=cat['status']['scope'],review=cat['review']['status'])
out['yaml']={'before':catalogue(P),'after':catalogue(H)}
cat=yaml.safe_load(read('lean/formalization.yaml'))
ids={s['id'].removeprefix('../') for s in cat['sources']}
rows=cat['status']['main_results']
out['build']={'manifest_entries':len(json.loads(read('lean/lake-manifest.json'))['packages']),'workflows':sorted(p for p in new if p.startswith('.github/workflows/'))}
out['catalogue']={h:re.search(r'(\d+) manuscripts organized into (\d+) families',read('README.md',h)).groups() for h in [P,H]}
out['configs']={}
for h,inv in [(H,new),(P,old)]:
 out['configs'][h]=sum(p.startswith('lean/ComparatorChallenges/') and p.endswith('.json') for p in inv)
history=read('history.md').split('\n## ')[1]
families={}
for i in [388,389,390,391]:
 part=history.split(f'family {i}')[1].split('\n*')[0]
 paths=re.findall(r'\((preprints/[^)]+?paper.pdf)\)',part)
 doc=read('lean/docs/'+str(i)+'.md')
 links=re.findall('ComparatorChallenges/([^/)]+).lean#L([0-9]+)(?:-L([0-9]+))?',doc)
 configs={}
 for name in sorted(set(x[0] for x in links)):
  config='ComparatorChallenges/'+name+'.json'
  c=json.loads(read('lean/'+config))
  sol='lean/'+c['solution_module'].replace('.','/')+'.lean'
  cha='lean/'+c['challenge_module'].replace('.','/')+'.lean'
  assert sol in new and cha in new
  assert all(int(end or start)<=len(read(cha).splitlines()) for entry,start,end in links if entry==name)
  soltext=read(sol);chatext=read(cha)
  def locate(s,th):
   match=re.search(r'\b(?:theorem|lemma|def)\s+(?:[\w.]+\.)?'+re.escape(th.rsplit('.',1)[-1])+r'\b',s)
   return s[:match.start()].count('\n')+1 if match else None
  targets={t:[locate(chatext,t),locate(soltext,t)] for t in c['theorem_names']}
  resolved={}
  for t,loc in targets.items():
   if loc[1] is not None:continue
   decl=next('lean/'+row['file'] for row in rows if row['declaration']==t)
   assert 'import '+decl[5:-5].replace('/','.') in soltext
   resolved[t]=[decl,locate(read(decl),t)]
   assert resolved[t][1] and loc[0]
  configs[name]=dict(imported_targets=resolved,solution=sol,challenge=cha,targets=targets,nanoda=c.get('enable_nanoda'),standard_axioms_only=set(c['permitted_axioms'])=={'Classical.choice','Quot.sound','propext'},catalogued=any(r.get('comparator_config')==config for r in rows))
 assert all(p in added for p in paths)
 families[i]=dict(papers=len(paths),paths=paths,listed_sources=len(ids.intersection(paths)),links=len(links),configs=configs)
def walk(starts):
 stack=list(starts); reached=set(); unknown=set()
 while stack:
  p=stack.pop()
  if p in reached:continue
  if p not in new:unknown.add(p);continue
  reached.add(p)
  stack.extend(imports.get(p,[]))
 return reached,unknown
all_reached=set()
for i,f in families.items():
 seen,missing=walk(v['solution'] for v in f['configs'].values())
 all_reached.update(seen)
 f['reachable']={'modules':len(seen),'missing_import_strings':len(missing),'lines':sum(counts[new[p]][0] for p in seen)}
out['all_reached']=len(all_reached)
out['families']=families
out['extra_pdf']=sorted({p for p in added if p.endswith('/paper.pdf')}-{p for f in families.values() for p in f['paths']})
print(json.dumps(out,indent=2,ensure_ascii=False))
