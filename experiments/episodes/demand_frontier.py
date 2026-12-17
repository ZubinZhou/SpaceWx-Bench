"""Enumerate every GB single run without expanding the shared loss polynomial."""
from pathlib import Path
import csv, json, sys
from collections import defaultdict
import numpy as np


def read(f):
    with f.open() as stream:
        return list(csv.DictReader(stream))


def table(path,rows):
    with path.open('x',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main(root):
    d=root/'demand'
    truth={t['target']:int(t['observed']) for t in read(d/'truth.csv')}
    scheduled=read(d/'schedule.csv')
    days=sorted(set(t['issue'][:10] for t in scheduled))
    idx={t:j for j,t in enumerate(days)}
    options=defaultdict(list)
    for t in read(d/'options.csv'):
        options[t['key']].append((idx[t['report']],int(t['prediction'])))
    n=len(days)
    K=146
    cost=np.zeros((n,K+1,12),dtype=np.int64)
    gain=np.zeros((n,12),dtype=np.int64)
    count=np.zeros_like(gain)
    for t in scheduled:
        if t['target'] not in truth:
            continue
        y=truth[t['target']]
        i=idx[t['issue'][:10]]
        h=int(t['lead'])-2
        chain=options[t['key']]
        assert [j for j,_ in chain]==list(range(i,i-len(chain),-1))
        losses=[abs(v-y) for _,v in chain]+[abs(int(t['fallback'])-y)]
        gain[i,h]=abs(int(t['reference'])-y)-losses[0]
        count[i,h]=1
        cost[i,:,h]=np.take(losses,np.arange(K+1),mode='clip')-losses[0]
    first=json.loads((root/'results/gb1.json').read_bytes())
    summary=[]
    leads=[]
    for drop in ['none','2022','2023','2024','2025']:
        ok=np.array([d[:4]!=drop for d in days])
        costs=cost*ok[:,None,None]
        m=count[ok].sum(0)
        g=gain[ok].sum(0)
        assert np.all(m==m[0])
        # Every start. Extending one run by a day affects only uses issued on that day.
        current=np.zeros((n+1,12),dtype=np.int64)
        worst=np.zeros(12,dtype=np.int64)
        ranges=[[] for _ in range(12)]
        total=0
        mask=[]
        by=np.zeros(12,dtype=np.int64)
        for k in range(K+1):
            if k:
                current=current[:-1]+costs[k-1:,k,:]
                pos=current.argmax(0)
                vals=current[pos,np.arange(12)]
                for j in np.flatnonzero(vals>worst):
                    ranges[j]=days[pos[j]:pos[j]+k]
                worst=np.maximum(worst,vals)
                i=int(current.sum(1).argmax())
                if current[i].sum()>total:
                    total=int(current[i].sum())
                    mask=days[i:i+k]
                    by=current[i].copy()
            shared=(int(g.sum())-total)/m.sum()
            separate=(g-worst).sum()/m.sum()
            assert total<=worst.sum()
            # With identical verification counts per horizon the two weightings agree.
            assert abs(shared-np.mean((g-by)/m))<1e-10
            summary.append(dict(exclude=drop,cap=k,uses=int(m.sum()),nominal=f'{g.sum()/m.sum():.9f}',
                                shared=f'{shared:.9f}',separate=f'{separate:.9f}',
                                mismatch=int(separate<=0<shared),lost=len(mask),
                                start=mask[0] if mask else '',end=mask[-1] if mask else ''))
            if k==14:
                if drop=='none':
                    assert max(abs(first[q]-val) for q,val in [('minimum',shared),('separate',separate)])<1.e-10
                for h in range(12):
                    alt=ranges[h]
                    leads.append(dict(exclude=drop,lead=h+2,n=m[h],nominal=f'{g[h]/m[h]:.9f}',
                               shared=f'{(g[h]-by[h])/m[h]:.9f}',own=f'{(g[h]-worst[h])/m[h]:.9f}',
                               gap_contribution=f'{(worst[h]-by[h])/m.sum():.9f}',
                               start=alt[0] if alt else '',end=alt[-1] if alt else ''))
    table(root/'results/one_run.csv',summary)
    table(root/'results/leads.csv',leads)
    print('GB single-run profiles',len(summary),len(leads))


if __name__=='__main__':
    if not __debug__:
        raise ValueError('assertions required')
    main(Path(sys.argv[1]))
