"""Rebuild historical R1/R2 bulletin decisions and fit cutoffs only to earlier years."""
from p0common import *
import protocol_data
from collections import defaultdict
def calibration(d):
    # Buffer longer than the longest lead. Never calibrate on a missing target.
    z=np.array(d.dates,'datetime64[s]')<np.datetime64(str(int(d.dates[-1][:4])+1)+'-01-01')-np.timedelta64(7,'D')
    z&=(d.y>=0)&(d.y<(15 if d.task=='R1' else 1))
    score=d.v[z,:,0]
    n=len(score)
    if d.task=='R1':
        candidates=np.sort(score,axis=0)[::-1]
        cut=[c for c in candidates[:n//20+1] if (score>c).any(1).sum()<=n//20][-1]
    else:cut=np.repeat(np.sort(score.max(1))[::-1][n//20],3)
    used=(score>cut).any(1).sum()
    assert used<=n//20 and (cut>=0).all()
    return cut,n,used
def run():
    protocol_data.load()
    sys.path.insert(0,os.environ['HIST'])
    import history as h
    ref=read(E/'findings/history_splits.csv')
    records=[];cal=[];summary=[]
    for task in ['R1','R2']:
        k=task=='R1'
        leads=np.array([24,48] if k else [47.5,35.5,23.5])
        keys='+'.join(str(v) for v in leads)
        period=[*range(2013,2019),2023,2024,2025,2026]
        datasets={yr:h.panel('IEM' if yr<=2018 else 'NOAA',yr,task) for yr in period}
        for yr,d in datasets.items():
            if yr==2023:continue
            positive=d.y>=(15 if k else 1)
            neg=(d.y>=0)&~positive
            groups=h.response.episodes(positive) if k else [np.array([i]) for i in np.flatnonzero(positive)]
            options=[('K5',np.array([14,14]))] if k else [('P10',np.repeat(9,3)),('P20',np.repeat(19,3))]
            if yr!=2013:
                for rule,train in [('prior_year',yr-1),('freeze_2013',2013)]:
                    val=datasets[train]
                    assert val.dates[-1]<d.dates[0]
                    cut,n,used=calibration(val)
                    cal.append(dict(task=task,year=yr,mode=rule,training=val.src,validation_year=train,negative=n,alerts=used,
                        cuts=' '.join(map(str,cut)),scale='Kp_thirds' if k else 'percent'))
                    options.append((rule,cut))
            for rule,cut in options:
                avail=d.ids[:,:,0]>=0
                alert=avail&(d.v[:,:,0]>cut)
                hit=np.array([(alert[g]&(leads[None,:]-3*(g-g[0])[:,None]>=12)).any(0) for g in groups],bool).reshape(-1,len(leads))
                hh=int(hit.any(1).sum());f=int(alert[neg].any(1).sum())*(3 if k else 1)
                # Extra value of 48h over 24h (R1), last update over first two (R2).
                h0=int(hit[:,:-1].any(1).sum());f0=int(alert[neg,:-1].any(1).sum())*(3 if k else 1)
                if rule in ('K5','P10','P20'):
                    r,=[r for r in ref if r['task']==task and int(r['year'])==yr and r['rule']==rule and r['inputs']==keys]
                    assert [hh,f,len(groups),neg.sum(),avail.sum()]==[int(r[q]) for q in ('hits','false','events','negative','available')]
                rec=dict(task=task,rule=rule,year=yr,source=d.src,events=len(groups),negative=neg.sum(),unknown=(d.y<0).sum(),
                    hits=hh,false=f,extra_hits=hh-h0,extra_false=f-f0,available=avail.sum(),total=avail.size)
                records.append(rec)
    for t,flag in [('R1','K5'),('R2','P10'),('R2','P20'),('R1','prior_year'),('R2','prior_year'),('R1','freeze_2013'),('R2','freeze_2013')]:
        for key,years in [('early',range(2013,2019)),('2024',[2024]),('main',[2025,2026]),('recent',[2024,2025,2026])]:
            v=[r for r in records if r['task']==t and r['rule']==flag and r['year'] in years]
            totals={col:sum(r[col] for r in v) for col in list(v[0])[4:]}
            rec=dict(task=t,rule=flag,period=key,first=v[0]['year'],last=v[-1]['year'],**totals,
                hit_rate=totals['hits']/totals['events'],false_fraction=totals['false']/totals['negative']/(3 if t=='R1' else 1),
                availability=totals['available']/totals['total'])
            summary.append(rec)
            if key in ['early','recent']:print(t,flag,key,totals['hits'],totals['events'],totals['false'],round(rec['false_fraction'],4))
    write('warning_years',records);write('warning_history',summary);write('historical_cuts',cal)
if __name__=='__main__':run()

