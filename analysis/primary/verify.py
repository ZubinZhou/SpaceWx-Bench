"""Offline validation of the published aggregates and split-to-primary calculation."""
from pathlib import Path
import csv,hashlib,math,tempfile
from primary import read,reduce_score,evaluate
root=Path(__file__).resolve().parent
def rows(k):return read(root/'results'/f'{k}.csv')
def eq(x,y,tol=1e-9):
    assert math.isclose(float(x),float(y),abs_tol=tol,rel_tol=0),(x,y)
def run():
    if not __debug__:raise RuntimeError('Do not use Python -O')
    manifest=root/'SHA256SUMS'
    if manifest.exists():
        for l in manifest.read_text(encoding='utf8').splitlines():
            checksum,fn=l.split('  ',1)
            assert hashlib.sha256((root/fn).read_bytes()).hexdigest()==checksum,fn
    scores=rows('primary');panels=rows('panels');s=rows('support')
    assert len(panels)==len(s)==len(rows('registry'))==len(rows('fold_hashes'))==13
    assert len(scores)==len(rows('resolution'))==7
    assert [sum(int(r[f]) for r in scores) for f in ['all_calls','primary_calls','verified']]==[67028,24089,23489]
    for r in scores:
        t=r['task'];rr=[a for a in panels if a['task']==t]
        assert sum(int(a['verified']) for a in rr)==int(r['verified'])
        assert sum(int(a['scheduled']) for a in s if a['task']==t)==int(r['primary_calls'])
        assert sum(int(a['calls']) for a in rows('registry') if a['task']==t)==int(r['all_calls'])
        for model,val in list(r.items())[8:]:
            v=reduce_score(rr,model)
            if v=='':assert not val
            else:eq(val,v)
        q,=[x for x in rows('resolution') if x['task']==t]
        eq(q['advantage'],float(r['ridge'])-float(r['LightGBM']))
        assert float(q['mde80_gain'])>0 and .798<float(q['power_gain'])<.803
        assert float(q['mde80_loss'])>0 and .798<float(q['power_loss'])<.803
        L=[a for a in rows('exploratory_leaders') if a['task']==t]
        best=sorted([m for m,v in list(r.items())[8:] if v],key=lambda m:float(r[m]))
        assert (L[0]['leader'],L[0]['reference'])==tuple(best[:2])
        for item in L:eq(item['advantage'],float(r[item['reference']])-float(r[best[0]]))
    P=0
    for i,r in enumerate(sorted(rows('resolution'),key=lambda v:float(v['p_boot']))):
        P=max(P,min(1,(7-i)*float(r['p_boot'])));eq(P,r['p_holm'])
    def decisions(span):
        return {q['task'] for q in rows('block_checks') if int(q['setting'])==span and float(q['p_holm'])<.05}
    assert decisions(28)=={'D2','D4','D5','D6'}
    assert decisions(14)&decisions(28)&decisions(56)=={'D4','D6'}
    A={(r['year'],r['task'],r['fit'],r['service'],r['metric']):r for r in rows('gap_services')}
    assert len(rows('gap_bounds'))==232 and len(rows('gap_margins'))==768
    for r in rows('gap_margins'):
        eq(sum(float(r[k]) for k in ('positive','tie','negative')),1)
        assert float(r['exact_low'])<=float(r['intact'])<=float(r['exact_high'])
        f=r['metric'];sgn=1
        if f=='minusF':f='F';sgn=-1
        a,b=(A[r['year'],r['task'],r['fit'],r[key],f] for key in ['a','b'])
        for k in ['intact','actual','mean']:eq(r[k],sgn*(float(a[k])-float(b[k])))
    for r in rows('solar_history'):
        eq(r['shift'],float(r['gap'])-float(r['retained_gap']))
        if r['scope']=='all':
            assert int(r['calls'])==73048 and int(r['kept'])==40953
            for k,f in [('ridge','calls'),('tree','calls')]:
                v=[q for q in rows('solar_years') if q['training']==r['training'] and q['refit']==r['refit']]
                eq(r[k],math.sqrt(sum(float(q[f])*float(q[k])**2 for q in v)/73048))
    for r in rows('year_mix'):eq(r['shift'],float(r['within_year'])+float(r['year_mix']))
    for r in rows('warning_history'):
        v=[a for a in rows('warning_years') if a['task']==r['task'] and a['rule']==r['rule'] and r['first']<=a['year']<=r['last']]
        for k in ['hits','false','events','available','negative']:eq(r[k],sum(float(a[k]) for a in v))
    for r in rows('historical_cuts'):
        assert r['validation_year']<r['year'] and int(r['alerts'])*20<=int(r['negative'])
    print('Verified seven primary scores, 13 panels, inference summaries, gap contrasts, 25 historical years and warning calendars.')
if __name__=='__main__':run()

