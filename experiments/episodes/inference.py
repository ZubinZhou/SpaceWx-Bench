"""Recreate both D2 families from additive block summaries only (NumPy)."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from paired import SPAN, STORM_SEED, fmt, draws, interval
from lock import SERVICES, ALL, EVENTS, YEARS, SEEDS, TEST, table

PERIODS={'1993-96':YEARS[:4],'2022-25':YEARS[4:]}


def read(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))


def contrasts():
    for k in 'OAN':
        for a,b in ('SL','LH','SH'):
            yield k+a+'-'+k+b, [k+a], [k+b]
    yield 'TS-TH',['TS'],['TH']
    for a,b in ('AN','ON','OA'):
        for v in 'SLH':
            yield a+v+'-'+b+v,[a+v],[b+v]
        yield a+'SL-'+b+'SL',[a+'S',b+'L'],[a+'L',b+'S']


def weights(ys):
    return {span:np.column_stack([draws(y,14,span,STORM_SEED) for y in ys]) for span in SPAN}


def evaluate(rows,samples,name):
    audit=[]
    for span in SPAN:
        items=samples[span]
        limits,note=interval(items,name,span)
        audit.append(note)
        assert len(items)==len(rows)
        for r,v,(lo,hi) in zip(rows,items,limits):
            assert abs(float(r['delta'])-v[0])<1e-7
            r[f'lo{span}'],r[f'hi{span}']=fmt(lo),fmt(hi)
    return audit


def losses(data,out):
    raw=read(data/'loss.csv')
    rows,points,robust=[],[],[]
    samples=defaultdict(list)
    for period,ys in PERIODS.items():
        W=weights(ys)
        for event in EVENTS:
            records=[t for t in raw if t['event']==event and int(t['year']) in ys]
            assert len(records)==112
            totals={}
            fields=['n','positives']+ALL
            for state in (0,1):
                arr=np.array([[float(t[k]) for k in fields] for t in records if int(t['active'])==state])
                totals[state]=arr.reshape(4*14,-1)
            combined=totals[0]+totals[1]
            byyear=combined.reshape(4,14,-1).sum(1)
            for group,A in [('all',combined),('quiet',totals[0]),('active',totals[1])]+[(str(y),byyear[j:j+1]) for j,y in enumerate(ys)]:
                sums=A.sum(0)
                p=dict(zip(ALL,sums[2:]*1000/sums[0]))
                points.append(dict(period=period,event=event,group=group,n=int(sums[0]),positive=int(sums[1]),
                                   **{k:fmt(q) for k,q in p.items()}))
                for key,plus,minus in contrasts():
                    diff=lambda s:sum(p[m+s] for m in plus)-sum(p[m+s] for m in minus)
                    vals=[diff(str(seed)) for seed in SEEDS] if not key.startswith('T') else []
                    robust.append(dict(period=period,event=event,group=group,contrast=key,delta=fmt(diff('')),
                                       **{'seed'+str(s):fmt(v) for s,v in zip(SEEDS,vals)}))
                    if not vals:
                        robust[-1].update({'seed'+str(s):'' for s in SEEDS})
            coeff=np.zeros((len(fields),len(list(contrasts()))))
            for j,(_,plus,minus) in enumerate(contrasts()):
                for k in plus:
                    coeff[fields.index(k),j]+=1000
                for k in minus:
                    coeff[fields.index(k),j]-=1000
            gains=combined@coeff
            for span,w in W.items():
                samples[span].extend(((w@gains)/(w@combined[:,0:1])).T)
            deleted=byyear.sum(0)-byyear
            delta=deleted@coeff/deleted[:,0:1]
            for j,(key,_,_) in enumerate(contrasts()):
                rows.append(dict(period=period,event=event,contrast=key,n=int(combined[:,0].sum()),
                            delta=fmt(gains[:,j].sum()/combined[:,0].sum()),
                            delete_min=fmt(delta[:,j].min()),delete_max=fmt(delta[:,j].max())))
    audit=evaluate(rows,samples,'loss',)
    table(out/'performance.csv',points)
    table(out/'sensitivity.csv',robust)
    table(out/'heads.csv',rows)
    return audit


def alerts(data,out):
    raw=read(data/'alarms.csv')
    matched=read(data/'matches.csv')
    rows,points,samples=[],[],defaultdict(list)
    rates={'FPR':('fp','neg'),'all6':('all6','all'),'all18':('all18','all'),
           'first6':('first6','first'),'first18':('first18','first')}
    for period,years in PERIODS.items():
        ys=[y for y in years if y in TEST]
        W=weights(ys)
        keys=[k for k in raw[0] if k not in ('year','block','model')]
        counts={}
        for m in SERVICES:
            rec=[t for t in raw if int(t['year']) in ys and t['model']==m]
            assert [(int(t['year']),int(t['block'])) for t in rec]==[(y,i) for y in ys for i in range(14)]
            counts[m]={k:np.array([int(t[k]) for t in rec],dtype=float) for k in keys}
            for i,y in enumerate(['all']+ys):
                totals={k:int(a.sum() if not i else a.reshape(3,14)[i-1].sum()) for k,a in counts[m].items()}
                points.append(dict(period=period,year=y,model=m,**totals,
                    months=36 if not i else 12,fp_per_month=fmt(totals['fp']/(36 if not i else 12)),
                    **{k+'_pct':fmt(100*totals[n]/totals[d]) for k,(n,d) in rates.items()}))
        for k in 'OANT':
            for v in ('S' if k=='T' else 'LS'):
                for name,(num,den) in rates.items():
                    old,new=counts[k+v],counts[k+'H']
                    assert np.array_equal(old[den],new[den])
                    diff=new[num]-old[num]
                    size=old[den]
                    ydiff=diff.reshape(3,14).sum(1)
                    ysize=size.reshape(3,14).sum(1)
                    omit=100*(diff.sum()-ydiff)/(size.sum()-ysize)
                    for span,w in W.items():
                        samples[span].append(100*(w@diff)/(w@size))
                    add=lost=''
                    if name!='FPR':
                        group='first' if name.startswith('first') else 'all'
                        subset=[t for t in matched if int(t['year']) in ys and t['head']==k and t['base']==v and
                                t['group']==group and t['lead']==name[len(group):]]
                        assert len(subset)==3
                        add,lost=[sum(int(t[key]) for t in subset) for key in ['added','lost']]
                        assert add-lost==diff.sum()
                    rows.append(dict(period=period,head=k,base=v,metric=name,n=int(size.sum()),
                            before=int(old[num].sum()),after=int(new[num].sum()),added=add,lost=lost,
                            delta=fmt(100*diff.sum()/size.sum()),delete_min=fmt(omit.min()),delete_max=fmt(omit.max())))
    audit=evaluate(rows,samples,'alerts')
    table(out/'operating.csv',points)
    table(out/'alerts.csv',rows)
    return audit


def main(data,out):
    if not __debug__:
        raise RuntimeError('Assertions required')
    out.mkdir(parents=True)
    audit=losses(data,out)+alerts(data,out)
    table(out/'families.csv',audit)
    print(audit)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
