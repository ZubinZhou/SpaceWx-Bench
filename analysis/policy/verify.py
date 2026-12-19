"""Check the offline result bundle using only the Python standard library."""
from pathlib import Path
import csv, hashlib, math, json
from collections import Counter
root=Path(__file__).resolve().parent
def read(s):
    with (root/'results'/(s+'.csv')).open(encoding='utf-8-sig') as h: return list(csv.DictReader(h))
def verify():
    if not __debug__:raise ValueError('Use normal Python without -O.')
    manifest=root/'SHA256SUMS'
    if manifest.is_file():
        for line in manifest.read_text().splitlines():
            sha,f=line.split('  ',1)
            assert hashlib.sha256((root/f).read_bytes()).hexdigest()==sha,f
    scores=read('r1_scores')
    refs=read('r1_calibration')
    assert [int(r['alerts']) for r in refs]==[127,126,127,12,127]
    assert all(int(r['allowed'])==127 for r in refs)
    for n,h,f in [('Bulletin',22,813),('Native',11,333),('Combined',21,756),('Always_fixed',10,234),('Always_cal',24,1074)]:
        group=[a for a in scores if a['scenario']=='available' and a['model']==n]
        assert [sum(int(a[k]) for a in group) for k in ['calls','absent','events','hits','false_hours','u48']]==[9648,630,104,h,f,48*h-f]
    for r in scores:
        year=r['year']; scenario=r['scenario']; name=r['model']
        ev=[a for a in read('r1_event_sets') if a['scenario']==scenario and a['year']==year]
        assert sum(int(a['events']) for a in ev)==int(r['events'])
        assert sum(int(a['events'])*int(a[name]) for a in ev)==int(r['hits'])
        if name.startswith('Always'):
            a,b=[q for q in scores if q['year']==year and q['model']==name]
            assert all(a[k]==b[k] for k in ['hits','false_hours','u48','brier'])
    for r in read('r1_changes'):
        i,j=r['baseline'],r['compare']
        ev=[q for q in read('r1_event_sets') if q['scenario']==r['scenario'] and q['year']==r['year']]
        for k,fun in [('added',lambda x:x[j]>x[i]),('lost',lambda x:x[j]<x[i]),
                      ('added_by_Bulletin',lambda x:x[j]>x[i] and x['Bulletin']=='1')]:
            assert sum(int(x['events']) for x in ev if fun(x))==int(r[k])
    for r in read('d2_verification'):
        assert int(r['n'])==8760 and abs(float(r['observed'])-float(r['published']))<1e-6
    s=read('d2_scores')
    assert len(s)==60 and len(read('d2_omit'))==17*12
    for r in s:
        assert math.isclose(float(r['gap'])-float(r['retained_gap']),float(r['shift']),abs_tol=1e-9)
        vals=[float(a['shift']) for a in read('d2_replicates') if all(a[k]==r[k] for k in ['scope','model','ref'])]
        assert math.isclose(sum(vals)/len(vals),float(r['shift']),abs_tol=1e-9)
    allrows=[r for r in s if r['scope']=='all' and (r['ref']=='history')==(r['model'] in ['PatchTST','TimesFM','DLinear'])]
    assert len(allrows)==9 and all(int(r['n'])==5841 and int(r['kept'])==4353 for r in allrows)
    assert all(abs(float(r['gap']))>abs(float(r['retained_gap'])) for r in allrows)
    assert len(read('reference'))==13 and len({r['task'] for r in read('reference')})==7
    print('Offline checks passed. R1 event sets and budgets, D2 shifts and replicates, seven-task reference panels.')
if __name__=='__main__':verify()

