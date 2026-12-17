"""GB rescore directly from issued forecasts. No terms, no calls to the optimization library."""
import csv, sys
import numpy as np
from pathlib import Path
from collections import defaultdict


def read(f):
    with f.open(newline='') as io:
        return list(csv.DictReader(io))


def main(tmp):
    if not __debug__:
        raise ValueError('assertions required')
    root=tmp/'demand'
    keys=read(root/'schedule.csv')
    truth={i['target']:int(i['observed']) for i in read(root/'truth.csv')}
    choices=defaultdict(list)
    days=sorted({t['issue'][:10] for t in keys})
    assert len(days)==1461
    idx={t:i for i,t in enumerate(days)}
    for r in read(root/'options.csv'):
        choices[r['key']].append((idx[r['report']],int(r['prediction'])))
    cases=[]
    K=146
    n=len(days)
    cost=np.zeros((n,K+1),dtype=np.int64)
    for row in keys:
        if row['target'] not in truth:
            continue
        ref=int(row['reference'])
        y=truth[row['target']]
        i=idx[row['issue'][:10]]
        chain=choices[row['key']]
        assert [j for j,v in chain]==list(range(i,i-len(chain),-1))
        backups=[abs(v-y) for j,v in chain]+[abs(int(row['fallback'])-y)]
        cost[i]+=np.take(backups,np.arange(K+1),mode='clip')-backups[0]
        cases.append((chain,abs(ref-y),y,int(row['fallback'])))
    size=len(cases)
    def replay(missing):
        return sum(q-abs(next((p for j,p in c if j not in missing),b)-y) for c,q,y,b in cases)
    normal=replay(set())
    # A missing suffix of length l ending at i charges the first l backups for issue i.
    # Score every run with start i in isolation, then work from right to left.
    intervals=np.zeros((n,K+1),dtype=np.int64)
    for k in range(1,K+1):
        intervals[:n+1-k,k]=intervals[:n+1-k,k-1]+cost[k-1:,k]
    worst={}
    prev=np.zeros((n+2,K+1),dtype=np.int64)
    for b in ('1','2','3','4','free'):
        cur=np.zeros_like(prev)
        right=cur if b=='free' else prev
        for i in range(n-1,-1,-1):
            cur[i]=cur[i+1]
            for k in range(1,min(K,n-i)+1):
                cur[i,k:]=np.maximum(cur[i,k:],intervals[i,k]+right[i+k+1,:-k])
        for k in [14,73,146]:
            worst[k,b]=normal-int(cur[0,k])
        prev=cur
    for r in read(tmp/'results/demand.csv'):
        ids={idx[t] for t in r['mask'].split('|') if t}
        k,b=int(r['cap']),r['segments']
        assert len(ids)<=k and (b=='free' or sum(j-1 not in ids for j in ids)<=int(b))
        value=replay(ids)
        assert value==worst.pop((k,b)) and abs(value/size-float(r['minimum']))<1.e-9
        if b=='free':
            assert round(value/size,2)=={14:10.95,73:-175.92,146:-372.68}[k]
    assert size==17484 and not worst
    print('15 direct GB replays and reverse optima. Scored uses',size)


if __name__=='__main__':
    main(Path(sys.argv[1]))
