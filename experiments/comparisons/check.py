"""Check published contrasts and counts with Python's standard library."""
from pathlib import Path
import csv,math
def table(name,**keys):
 with (Path(__file__).parent/(name+'.csv')).open(encoding='utf8',newline='') as f:
  return [v for v in csv.DictReader(f) if all(v[k]==str(x) for k,x in keys.items())]
def total(name,k,**keys):return sum(int(v[k]) for v in table(name,**keys))
def close(a,b):assert math.isclose(float(a),float(b),abs_tol=1e-9)
if not __debug__:raise ValueError('Enable assertions')
m=table('matrix')
assert len(m)==13 and len(set(v['task'] for v in m))==7
for r in m:
 for k in ['ridge','tree']:
  close(float(r[k+'_min'])-float(r[k+'_full']),r['info_'+k+'_gain'])
  close(float(r[k+'_full'])-float(r[k+'_filtered']),r[k+'_apparent_gain'])
for r in table('windows'):close(float(r['before'])-float(r['after']),r['gain'])
for r in table('modern',task='D3'):
 if r['model'] in ['PatchTST','DLinear','iTransformer']:
  assert (float(r['ridge_minus_model'])*float(r['filtered_gap'])<0)==r['panel'].startswith('psp-')
assert total('kp','n')==9656 and total('links','calls')==9648
for k,v in [('primary',9018),('backup',12539),('eligible',21557),('chains',6602)]:assert total('links',k)==v
for r in table('kp_gains'):
 a,=table('kp',year=r['year'],lead=r['lead'])
 close(float(a[r['before']])-float(a[r['after']]),r['gain'])
for l,n in [('M1+',205),('M5+',45),('X1+',22)]:
 assert total('flare','positive',cycle=2,level=l)==n
 assert total('flare','n',cycle=2,level=l)==598
for r in table('flare_class',stratum='all'):
 a,=table('flare',year=r['year'],level=r['level'],cycle=r['cycle'])
 close(a['gain_over_first'],r['mean_gain_vs_first'])
assert total('single','any_change',model='linear')==141
assert total('translation','extra_hits',task='R1',scenario='available',effect='info_ridge')==10
assert total('translation','extra_false',task='R1',scenario='available',effect='info_ridge')==423
print('Verified seven tasks, 13 panels, sample and input contrasts, 21,557 Kp links and warning costs.')
