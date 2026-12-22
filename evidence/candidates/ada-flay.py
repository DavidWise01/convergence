"""Run python ada-flay.py to replay structural counts from the adjacent record.
To rescan original text with Python 3.10+: python ada-flay.py open_text.json local_text.json
Inputs are UTF-8 maps of source ID to an array of retrieved lines (OpenAI,
the 1843 transcription and a short control excerpt) or whole file strings
(GitHub, with ud0 a filename-stem map). Use matching extractions for exact
counts. Published results include digests, no third-party articles.
"""
import re, json, hashlib, itertools, sys, unicodedata
from pathlib import Path
def check(b):
    if not b: raise ValueError('source or control mismatch')
def digest(t):return hashlib.sha256(t.encode()).hexdigest()
def clean(x):
    x=unicodedata.normalize('NFKC',x).replace('\u2060','')
    x=re.sub(r'【\d+†([^】]*)】',r'\1',x)
    return re.sub(r'^\s*(?:#+\s+|[-*>]\s+)+','',x).strip()
def words(x):return re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*",x,re.UNICODE)
def syl(w):
    w=re.sub('[^a-z]','',w.lower())
    if not w:return 0
    s=w
    if re.search('[^td]ed$',s):s=s[:-2]+'d'
    if re.search('[^aeiousxzc]es$',s):s=s[:-2]+'s'
    if re.search('[^aeiouy]e$',s) and not re.search('[^aeiouy]le$',w) and re.search('[aeiouy]',s[:-1]):s=s[:-1]
    return max(1,sum(2 if g=='eo' else 1 for g in re.findall('[aeiouy]+',s)))
def rhythm(ls):return [sum(map(syl,re.findall("[A-Za-z]+",x))) for x in ls]
def groups(ls):
    out=[];g=[]
    for line in ls+['']:
        if line:g.append(line)
        elif g:out.append(g);g=[]
    return out
def windows(x,k):return [x[i:i+k] for i in range(len(x)-k+1)]
def lines_of(xs):return [line for group in xs for line in group]
def initials(z):return ''.join(words(l)[0][0].upper() if words(l) else '?' for l in z)
shape=[3,6,9];meter=[5,5,5,7,7,5,5,7,7,7]
def numseq(z):return r'(?<!\w)'+r'(?:[\s,./·:|→–—\-]+)'.join(map(str,z))+r'(?!\w)'
def inspect(ls):
    a=[clean(x) for x in ls];b=[x for x in a if x];gg=groups(a)
    w3=windows(b,3);wg=windows(gg,3);flat='\n'.join(a).lower()
    counts=[list(map(lambda line:len(words(line)),z)) for z in w3]
    lengths=[[len(i) for i in z] for z in wg]
    cand=[lines_of(z) for z,c in zip(wg,lengths) if c==shape]
    return dict(total_lines=len(a),nonempty=len(b),triples=len(w3),group_triples=len(wg),
        literal_369=len(re.findall(numseq(shape),flat)),spelled_369=len(re.findall(r'\bthree[\s,;/-]+(?:then )?six[\s,;/-]+(?:(?:then|and) )?nine\b',flat)),
        words_369=counts.count(shape),other_word_orders={''.join(map(str,q)):counts.count(list(q)) for q in itertools.permutations(shape) if list(q)!=shape},
        groups_369=len(cand),loom_meter_with_groups=sum(rhythm(z)==(meter*2)[:18] for z in cand),
        loom_meter_anywhere=sum(z==(meter*2)[:18] for z in windows(rhythm(b),18)),
        ada_initials=sum(initials(z)=='ADA' for z in w3),
        ada_plus_loom=sum(initials(z[:3])=='ADA' and rhythm(z)==(meter*2)[:18] for z in cand),
        music_levels=len(re.findall(numseq([1,2,3,0,3,2,1]),flat)),
        note_terms={t:len(re.findall(r'\b'+re.escape(t)+r'\b',flat)) for t in ['lovelace','music','poetical science','waka','poem','poetry','stanza','davidwise01']},
        source_strings={s:flat.count(s) for s in ['symbols carry possibility','ordered instructions transform relationships into expressions','a seam on the cloth','dark cloth holds the seam','a page waits, unlit','{{i}}','loom, card and engine','3 / 6 / 9 · waka']},
        sha256_utf8_lf=digest('\n'.join(ls)))
def projection(ls):
    clean_lines=[clean(x) for x in ls]
    return [[len(words(x)),rhythm([x])[0],initials([x]) if initials([x]) in ['A','D'] else '-'] if x else None for x in clean_lines]
def replay(rows):
    keep=[r for r in rows if r is not None]
    w,s,c=zip(*keep)
    blocks=windows(groups(rows),3)
    layouts=[lines_of(z) for z in blocks if list(map(len,z))==shape]
    return dict(total_lines=len(rows),nonempty=len(keep),triples=len(w)-2,group_triples=len(blocks),
                words_369=windows(w,3).count(tuple(shape)),
                groups_369=len(layouts),
                ada_initials=sum(''.join(z)=='ADA' for z in windows(c,3)),
                loom_meter_anywhere=windows(s,18).count(tuple((meter*2)[:18])),
                loom_meter_with_groups=sum([r[1] for r in z]==(meter*2)[:18] for z in layouts),
                ada_plus_loom=sum([r[1] for r in z]==(meter*2)[:18] and ''.join(r[2] for r in z[:3])=='ADA' for z in layouts),
                other_word_orders={''.join(map(str,q)):windows(w,3).count(q) for q in itertools.permutations(shape) if list(q)!=shape})
if len(sys.argv)==1:
    record=json.loads(Path(__file__).with_name('2026-12-21-ada-flay.json').read_text())
    for k,v in record['derived_rows'].items():
        metrics=replay(v)
        expected=record['tests']['pages'][k] if k in record['tests']['pages'] else record['control_layouts'][k]
        check(all(expected[i]==x for i,x in metrics.items()))
        print(k,'PASS',metrics['words_369'],metrics['groups_369'],metrics['ada_plus_loom'])
    sys.exit(0)
web,git=[json.loads(Path(p).read_text(encoding='utf-8')) for p in sys.argv[1:]]
loom=git['ud0']['the-loom']
stanzas=re.findall('<div class="stanza">(.*?)</div>',loom)
poem=[re.findall('<span class="ln">(.*?)</span>',s) for s in stanzas]
lines=lines_of(poem);lengths=list(map(len,poem))
seed=[x.strip('*') for x in git['reincarnation'].split('## Seed poem · 3 / 6 / 9')[1].splitlines() if x.startswith('*')]
music=json.loads(re.search(r'var PHRASE=(\[.*?\])',git['poetical-science']).group(1))
check(lengths==shape and len(lines)==18 and rhythm(lines)==(meter*2)[:18])
check(initials(lines[:3])=='ADA' and music==[1,2,3,0,3,2,1])
check([len(words(s)) for s in seed]==shape)
check('ADA · 3 / 6 / 6' in git['quanta'])
check("['LOOM','CARD','ENGINE'][i%3]" in git['mayhem'])
check(len(git['ud0'])==15)
sample=lines_of([g+[''] for g in poem])
pos=inspect(sample);check(pos['ada_plus_loom']==1)
check(inspect(seed)['words_369']==1)
check(inspect([str(music)])['music_levels']==1)
bad=sample[:];bad[0]+=' moon'
check(inspect(bad)['groups_369']==1 and inspect(bad)['loom_meter_with_groups']==0)
bad=sample[:];bad[0]='The seam on the cloth.'
check(inspect(bad)['loom_meter_with_groups']==1 and inspect(bad)['ada_plus_loom']==0)
check(inspect(['3/6/6'])['literal_369']==0 and inspect(['3 / 6 / 9'])['literal_369']==1)
check(inspect(seed[::-1])['words_369']==0)
control=inspect(web['poemcontrol'][66:86])
check(control['groups_369']==1 and control['loom_meter_with_groups']==0)
check('compose' in web['historical'][206] and 'Jacquard' in web['historical'][227])
check(sum('class="ln"' in v for v in git['ud0'].values())==1)
result={'author_sources':{'mythos_words':list(map(lambda x:len(words(x)),seed)),'loom_groups':lengths,'loom_initials':initials(lines[:3]),'loom_syllable_estimates':rhythm(lines),'seams_html_pages':15,'seams_with_ln_spans':1,'poetical_science_levels':music,'quanta_019_label':[3,6,6],'mayhem_turns':['LOOM','CARD','ENGINE']},
        'controls':'PASS','earlier_poem':control,
        'pages':{k:inspect(web[k]) for k in ['voy','game','phys','c36']},
        'game_prompts':[inspect(web['game'][i:j]) for i,j in [(262,287),(294,296),(299,308)]]}
raw={k:web[k] for k in result['pages']}
raw.update({'seed':seed,'loom':sample,'control_2021':web['poemcontrol'][66:86]})
new={'tests':result,'derived_rows':{k:projection(v) for k,v in raw.items()},'control_layouts':{k:inspect(raw[k]) for k in ['seed','loom','control_2021']}}
print(json.dumps(new,ensure_ascii=False))
