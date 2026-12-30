"""python3 bitnet-010-check.py results.json [weights_directory]
Run next to bitnet-009-check.py with NumPy. No training imports. Optional
weights produced by bitnet-010.py enable an independent float64 forward replay.
"""
from pathlib import Path
import sys,runpy,itertools,json
old=runpy.run_path(str(Path(__file__).with_name('bitnet-009-check.py')))
import numpy as np
play,feature,check=[old[k] for k in ['play','feature','check']]
X=list(itertools.product([-1,0,1],repeat=4))
Y=np.array([a+1 for a,b,c,d in X])
M=['ordered','signed','direct']
Z={m:np.array([feature(t,m) for t in X]) for m in M}
# Use signed coordinates to group equal readings, separate from trainer's channel formula.
def coord(a,b,c):return (a+b+c,a-c)
R=[(coord(a,b,c),coord(b,c,d)) for a,b,c,d in X]
def verify(d,folder):
    check(d['id']=='BITNET-010' and d['patterns']==list(map(list,X)) and d['loops']==[1,2,3,4,5,8,13])
    check(d['models']==1350 and d['repeats']==5 and len(d['protocols'])==6)
    check(len(set(R))==81 and len(set(r[0] for r in R))==23)
    check(all(len(np.unique(z,axis=0))==81 for z in Z.values()))
    worst=0.
    held=models=0
    for kind,slots,nf in [('previous',[0],9),('current',[1],9),('joint',[0,1],27)]:
        original=d['protocols'][kind]
        for key in [kind,kind+'_control']:
            p=d['protocols'][key]
            check(p['folds']==nf and len(p['rows'])==5*nf and len(p['assignment'])==5)
            check(p['assignment']==original['assignment'])
            hits={m:np.full((5,7,81),-1,int) for m in M}
            exposed=[]
            for i,row in enumerate(p['rows']):
                s,f=divmod(i,nf)
                part=np.array(p['assignment'][s])
                check(part.shape==(81,) and set(part)==set(range(nf)))
                ref=original['rows'][i]
                tr,va,te=[row[k] for k in ['train','validation_ids','test']]
                check(te==np.where(part==f)[0].tolist()==ref['test'] and va==ref['validation_ids'])
                check(all(x==sorted(set(x)) and set(x)<=set(range(81)) for x in [tr,va,te]))
                check(len(set(tr+va+te))==len(tr+va+te))
                check(np.all(np.bincount(Y[te],minlength=3)==27//nf))
                check(sorted(Y[tr])==sorted(Y[ref['train']]) and set(Y[tr])==set(Y[va])=={0,1,2})
                check(row['fit_seed']==(1000 if nf==9 else 3000)+i)
                banned={j:{R[t][j] for t in te} for j in slots}
                union=set().union(*banned.values())
                eligible=[t for t in range(81) if union.isdisjoint(R[t])]
                check(set(va)<=set(eligible))
                check(all(R[t][j] not in banned[j] for t in tr for j in slots))
                if nf==9:
                    j=slots[0]
                    check(te==[t for t in range(81) if R[t][j] in banned[j]])
                    check(va==[t for t in eligible if part[t]==(f+1)%9])
                    check(all(part[t]!=(f+1)%9 for t in tr))
                else:check(np.all(np.bincount(Y[va])==3))
                overlap=len(set(tr)-set(eligible))
                if key==kind:check(sorted(tr+va)==eligible and overlap==0)
                else:check(overlap>0)
                exposed.append(overlap)
                for m,z in Z.items():
                    obs=row[m]
                    pred=np.array([list(map(int,a)) for a in obs['predictions']])
                    check(pred.shape==(7,len(te)) and np.isin(pred,[0,1,2]).all())
                    check(obs['checkpoint'] in [140,245,350,455,560])
                    hits[m][s][:,te]=pred==Y[te]
                    if folder:
                        out=play(z,Path(folder)/f'{key}-{s}-{f}-{m}.npz',tr)
                        check(np.array_equal(pred,out[:,te].argmax(axis=2)))
                        check(np.array_equal(obs['train_hits'],(out[:,tr].argmax(axis=2)==Y[tr]).sum(axis=1)))
                        loss=-np.log(out[:,te,Y[te]]).mean(axis=1)
                        logp=-np.log(out[:,va])
                        val_loss=(12*logp[:,range(len(va)),Y[va]]+logp.sum(axis=2)).mean()/15
                        err=max(abs(loss-obs['test_loss']).max(),abs(val_loss-obs['validation']))
                        worst=max(worst,err)
                        check(err<1e-5)
                    models+=1
                    held+=pred.size
            for m,h in hits.items():
                check(h.min()>=0)
                summary=p['summary'][m]
                train=np.mean([np.array(r[m]['train_hits'])/len(r['train']) for r in p['rows']],axis=0)
                loss=np.mean([r[m]['test_loss'] for r in p['rows']],axis=0)
                for field,expected in [('correct',h.sum(axis=(0,2))),('by_repeat',h.sum(2)),
                     ('pattern_hits',h.sum(0)),('unanimous_correct',h.all(0).sum(1)),
                     ('never_correct',(~h.any(0)).sum(1)),('train_accuracy',train),('test_loss',loss)]:
                    check(np.allclose(summary[field],expected,rtol=0,atol=1e-12))
            print(key,'opposite-slot exposures per training set',min(exposed),max(exposed))
        for m in M:
            a=np.array(original['summary'][m]['by_repeat'])[:,1]
            b=np.array(p['summary'][m]['by_repeat'])[:,1]
            print(kind,m,a.sum(),b.sum(),'paired differences',a-b)
    check(models==1350 and held==51030)
    print(models,'fits,',held,'predictions verified. Full weight replay:',bool(folder),'Max loss error:',worst)

if __name__=='__main__':
    d=json.loads(Path(sys.argv[1]).read_text())
    verify(d.get('results',d),sys.argv[2] if len(sys.argv)>2 else None)
