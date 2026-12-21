"""Cinnamon 02. Python 3. Optional private source check: pass the EPUB path.
The scores are computed from manual annotations. No model inference.
"""
import sys, re, zipfile, json
from collections import Counter
from itertools import permutations

labels = 'Vocabulary Register Evidence Authority Certainty Agency'.split()
# Previous assistant's descriptions, without the heading text. Columns:
# description, best broad topic, explicit mechanism (None if underdetermined).
rows = [
    ('Renames your concepts', 'Vocabulary', None),
    ('Rewrites your technical language', 'Register', None),
    ('Removes identifying references', 'Evidence', 'Evidence'),
    ('Changes who appears responsible', 'Agency', None),
    ('Alters the strength of claims', 'Certainty', None),
    ('Obscures who originated the action', 'Agency', 'Agency'),
]
# The Git digest has a list of names, with no descriptions for the six items.
def score(predictions):
    def hits(order):
        return sum(x == y for x,y in zip(labels,order))
    observed = hits(predictions)
    hist = Counter(hits(p) for p in permutations(predictions))
    assert sum(hist.values()) == 720
    return dict(matches=observed, unassigned=predictions.count(None),
                distinct=len(set(predictions)-{None}),
                missing=sorted(set(labels)-set(predictions)),
                histogram=dict(sorted(hist.items())),
                at_least_observed=sum(n for k,n in hist.items() if k>=observed))

def check_source(path):
    with zipfile.ZipFile(path) as z:
        source = ' '.join(re.sub('<[^>]+>', ' ', z.read('EPUB/text/ch005.xhtml').decode()).split())
    assert re.findall(r'\d\. (\w+) flattening\.',source)==labels
    assert all(t in source for t in ['citation of specific law','attribution of action',
                                      'more common synonym','casual equivalents',
                                      'general reference','hedged one'])
if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    if len(sys.argv)>1:
        check_source(sys.argv[1])
    assert len(rows)==len(labels)==6
    assert not any(l.lower() in d.lower().split() for l in labels for d,_,_ in rows)
    topics=[r[1] for r in rows]
    direct=[r[2] for r in rows]
    # Matched controls: identical labels and size, correct vs rotated descriptions.
    result={k:score(v) for k,v in [
        ('broad',topics),('explicit_loss',direct),('names_only_masked',[None]*6),
        ('aligned_control',labels),('rotated_control',labels[1:]+labels[:1])]}
    assert result['aligned_control']['matches']==6 and result['rotated_control']['matches']==0
    assert result['broad']['missing']==['Authority']
    print(json.dumps(result,indent=2))
