import csv,math
from pathlib import Path
root=Path(__file__).resolve().parent
def rows(name):
 with (root/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
if not __debug__:raise ValueError('Enable assertions')
d={(r['year'],r['scope']):r for r in rows('dst')}
a,b=d['both','all'],d['both','external']
assert [int(r[k]) for r in (a,b) for k in ('calls','storm')]==[5841,65,4353,28]
for r in rows('substitute'):
 for s,k in [('all','full'),('external','subset')]:
  assert math.isclose(float(d[r['year'],s][r['model']+'_full']),float(r[k]),abs_tol=1e-9)
 assert abs(float(r['substituted'])-float(r['subset']))<0.0001
for r in rows('uncertainty'):
 if r['base']=='all':
  y,k=r['year'],r['metric']
  assert math.isclose(float(r['all_minus_external']),float(d[y,'all'][k])-float(d[y,'external'][k]),abs_tol=1e-9)
for k,n in zip(['matched','edges','first','restored','shared','both','late','value_or_coverage'],[9648,21557,9018,6602,1192,17,35,20]):
 assert sum(int(r[k]) for r in rows('latency'))==n
assert [int(r['n']) for r in rows('speed') if r['year']=='all' and r['scope'] in ['all','complete']]==[39926,32882]
print('External comparison tables agree.')
