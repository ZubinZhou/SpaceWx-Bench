from pathlib import Path
from statistics import mean
import csv,os
def rows(f):
 with f.open(encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
def report():
 folder=Path(os.environ['EXPERIMENTS'])/'unified/stability/out'
 exact=rows(folder/'methods.csv')
 samples=rows(folder/'samples.csv')
 times=rows(folder/'timing.csv')
 isolated=rows(Path('out/isolated.csv'))
 result=[]
 for metric in ['H','U']:
  for r in ['2','4','free']:
   sel=lambda x:x['metric']==metric and x['runs']==r
   key=lambda x:(x['period'],x['a'],x['b'])
   data={key(x):x for x in exact if sel(x)}
   assert len(data)==110
   for m in ['ind','minimum','greedy','sample100','sample1000','sample10000']+(['span','segment'] if r=='2' else []):
    sample=m.startswith('sample')
    group=[x for x in samples if sel(x) and x['B']==m[6:]] if sample else list(data.values())
    col='sample_' if sample else '' if m=='minimum' else m+'_'
    gaps=[];flips=0;strict=0;matches=0;true=0
    for x in group:
     y=data[key(x)]
     a,b=int(x[col+'low']),int(x[col+'high']);l,h=int(y['low']),int(y['high'])
     bound=m in ('ind','span','segment','minimum')
     assert (a<=l<=h<=b) if bound else (l<=a<=b<=h)
     flips+=a<0<b;true+=l<0<h
     strict+=a>0 or b<0;matches+=a==l and b==h
     gaps.extend([abs(a-l),abs(b-h)])
    n=len(group)//110;assert n==(20 if sample else 1)
    tt=[float(x['seconds'])*1000 for x in times if sel(x) and x['method']==m]
    fresh=[x for x in isolated if r=='2' and x['metric']==metric and x['method']==('sample' if m=='sample10000' else m)]
    result.append(dict(metric=metric,runs=r,method=m,certified=strict/n if bound else '',missed_reversals=(true-flips)/n if m=='minimum' or not bound else '',exact_both=matches/n,endpoint_MAE=mean(gaps),max_error=max(gaps),archived_ms_per_window=mean(tt) if tt else '',isolated_ms=mean(float(x['ms']) for x in fresh) if fresh else '',process_peak_MiB=max(float(x['peakMiB']) for x in fresh) if fresh else ''))
 with open('out/efficiency.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=result[0]);w.writeheader();w.writerows(result)
if __name__=='__main__':report()
