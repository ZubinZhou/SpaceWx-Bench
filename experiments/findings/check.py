"""Check the paper contrasts from the published score tables."""
import csv
from pathlib import Path
P=Path(__file__).resolve().parent
def rows(name):
    with (P/(name+'.csv')).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))
def require(ok):
    if not ok:
        raise ValueError('Unexpected comparison')
m=rows('matrix')
z=[float(x['TimesFM'])>float(x['history']) for x in m if x['TimesFM']]
require((len(m),len(z),sum(z))==(13,7,6))
r=[x for x in rows('links') if x['model']=='trend']
require([(int(x['scenarios']),int(x['top_changes'])) for x in r]==[(981,0),(292,6),(287840,10715)])
p=rows('pairs')
require(len(p)==2034)
for x in p:
    l,h=int(x['low']),int(x['high'])
    require(l<=int(x['intact'])<=h and int(x['sign'])==int(l>0)-int(h<0))
def order(tag,metric):
    return {(x['year'],x['a'],x['b']):int(x['sign']) for x in p if x['rule']==tag and x['pct']=='5' and x['metric']==metric}
a,b,c=[order(k,'H') for k in ('joint5','favor24','favor48')]
u=order('joint5','U48')
require(len(a)==110 and sum(map(abs,a.values()))==28)
require(sum(a[k]==b[k]==c[k]!=0 for k in a)==12)
require(all(x['union']==x['joint_target'] for x in rows('calibration') if x['rule'] in ['joint5','favor24','favor48']))
require([sum(a[k]!=0 and a[k]*u[k]==d for k in a) for d in [1,0,-1]]==[18,9,1])
g={(v['year'],v['name']):v for v in rows('gap_models')}
def gap(y,i,j):
    def delta(k):
        return int(g[y,i][k])-int(g[y,j][k])
    return delta('H')*delta('gap_H')<0
require(sum(gap(*k) for k in a)==1)
print('Verified 13 panels, 2034 ranges, matched allocations, archive deletion and warning costs.')
