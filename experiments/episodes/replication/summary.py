"""Offline paired score reanalysis from deidentified 28-day totals."""
from pathlib import Path
import numpy as np, csv, os
from collections import defaultdict
os.chdir(Path(__file__).resolve().parent)
def read(f):
    with open(f+'.csv',newline='') as h:return list(csv.DictReader(h))
def write(f,r):
    with open(f+'.csv','w',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(r[0]));w.writeheader();w.writerows(r)
def counts(rows,k):return np.array([float(t[k]) for t in rows])
records=read('receipts')
assert len({r['name'] for r in records})==len(records)==190
models=['TCN','GRU','MLP']
names=[m+v for m in models for v in 'SMLH']+['TreeS','TreeH']
b=read('blocks');a=read('alerts');seed=read('seeds')
assert len(b)==504 and len(seed)==432 and len(a)==112
def draws(span):
    chunks=[]
    for y in range(2001,2005):
        n=392//span
        z=np.random.default_rng(3227+span*10000+y).multinomial(n,[1/n]*n,10000)
        chunks.append(np.repeat(z,span//28,1))
    return np.vstack([np.ones((1,56)),np.column_stack(chunks),np.repeat(1-np.eye(4),14,axis=1)])
W={k:draws(k) for k in (28,56)}
series=defaultdict(list);table=[];levels=[];alarm=[]
def add(fam,ev,state,model,what,V,seeds=()):
    point=V[28][0];assert abs(point-V[56][0])<1e-7
    row=dict(family=fam,target=ev,state=state,model=model,contrast=what,estimate=point,
        drop_year_min=min(V[28][-4:]),drop_year_max=max(V[28][-4:]),seed_min=min(seeds,default=''),seed_max=max(seeds,default=''))
    table.append(row);series[fam].append((row,V))
for ev in ['presence','entry','ahead']:
    for g,tag in enumerate(['quiet24','recovered','active','all']):
        r=[t for t in b if t['event']==ev]
        assert [(int(t['year']),int(t['block']),int(t['state']))for t in r]==[(y,i,j) for y in range(2001,2005)for i in range(14)for j in range(3)]
        def z(k):
            v=counts(r,k).reshape(-1,3)
            return v.sum(1) if g==3 else v[:,g]
        n=z('n')
        assert n.sum()>0
        levels.append(dict(target=ev,state=tag,n=int(n.sum()),positive=int(z('pos').sum()),**{k:1000*z(k).sum()/n.sum() for k in names}))
        scores={span:{k:1000*(w@z(k))/(w@n) for k in names} for span,w in W.items()}
        for m in models+['Tree']:
            pairs=['SH'] if m=='Tree' else ['SL','SM','ML','LH','SL-LH','TS-H']
            for pair in pairs:
                if g!=3 and (ev!='presence' or pair not in ('SL','ML','LH','SL-LH')):continue
                def diff(s):
                    if pair=='TS-H':return s['TreeS']-s[m+'H']
                    if pair=='SL-LH':return s[m+'S']-2*s[m+'L']+s[m+'H']
                    return s[m+pair[0]]-s[m+pair[1]]
                reps=[]
                if m!='Tree' and g==3 and pair!='TS-H':
                    for j in (11,37,71):
                        vals={v:sum(float(t['loss']) for t in seed if t['event']==ev and int(t['seed'])==j and t['model']==v)*1000/n.sum() for v in names}
                        reps.append(diff(vals))
                fam='states' if g!=3 else 'primary' if ev=='presence' and pair=='SL-LH' else 'other'
                add(fam,ev,tag,m,pair,{k:diff(s) for k,s in scores.items()},reps)
        if ev=='presence' and g==3:
            for a1,a2 in [('TCN','GRU'),('TCN','MLP'),('GRU','MLP')]:
                for control in 'SM':
                    def gap(s,k):return s[k+control]-2*s[k+'L']+s[k+'H']
                    add('posthoc','presence','all',a1+'-'+a2,control+'L-LH',
                        {k:gap(s,a1)-gap(s,a2) for k,s in scores.items()})
for method in ('prior','equal'):
    r=[t for t in a if t['method']==method]
    assert len(r)==56
    E=counts(r,'events');N=counts(r,'neg')
    for m in names:
        H=counts(r,m);F=counts(r,m+'_fp')
        alarm.append(dict(method=method,model=m,events=int(E.sum()),hits=int(H.sum()),neg=int(N.sum()),fp=int(F.sum()),FPR=100*F.sum()/N.sum()))
        if m[-1] not in 'SL':continue
        comp=m[:-1]+'H'
        d=counts(r,comp)-H
        assert np.array_equal(d,counts(r,m+'_added')-counts(r,m+'_lost'))
        for kind,delta,den in [('hit_pp',d,E),('fp_pp',counts(r,comp+'_fp')-F,N)]:
            add('warning','ahead18',method,m,kind,{s:100*(w@delta)/(w@den) for s,w in W.items()})
        alarm[-1]['added']=int(counts(r,m+'_added').sum())
        alarm[-1]['lost']=int(counts(r,m+'_lost').sum())
for f,group in series.items():
    for span in W:
        data=np.stack([v[span][:10001] for row,v in group],1)
        assert np.isfinite(data).all()
        sd=data[1:].std(axis=0,ddof=1);mask=sd>1e-11
        q=np.quantile(np.max(np.abs((data[1:,mask]-data[0,mask])/sd[mask]),1),.95)
        for j,(row,_) in enumerate(group):
            row['lo'+str(span)]=row['estimate']-q*sd[j] if mask[j] else ''
            row['hi'+str(span)]=row['estimate']+q*sd[j] if mask[j] else ''
    print(f,len(group))
for r in alarm:
    for key in ['added','lost']:r.setdefault(key,'')
write('contrasts',table);write('alarm_summary',alarm);write('levels',levels)
