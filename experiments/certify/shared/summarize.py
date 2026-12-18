"""Evaluate the frozen gates using candidate identities, not pooled counts."""
import csv,itertools
from audit import save,here
from fractions import Fraction
def read(name):
    with (here/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
m,p,b=map(read,['methods','protocols','budget'])
def pick(rows,**kw):
    return [x for x in rows if all(x[k]==str(v) for k,v in kw.items())]
def wins(rows,k,cut=1):
    return {(x['a'],x['b']) for x in rows if int(x[k])>=cut}
def keep(rows,k):
    return {x[n] for x in rows for n in 'ab'}-{b for a,b in wins(rows,k)}
def names(items):
    return ' '.join(sorted(items))
def pairs(items):
    return ' '.join(sorted(a+'>'+b for a,b in items)) or '-'
summ=[]
for x in m:
    # Give each pair the best of all controls before the segment calculation.
    x['before_segments']=max(int(x[k]) for k in ['independent','old','span','day'])
for (y,rule),rows in itertools.groupby(m,key=lambda x:(x['period'],x['rule'])):
    rows=list(rows)
    for k in ['independent','old','span','combined','day','before_segments','segment','strongest','exact']:
        assert wins(rows,k)<=wins(rows,'exact')
        summ.append(dict(period=y,rule=rule,method=k,strict=len(wins(rows,k)),
                    equal=sum(x[k]==x['exact'] for x in rows),keep=names(keep(rows,k)),
                    extra_exact=pairs(wins(rows,'exact')-wins(rows,k))))
save('method_summary',summ)
print('segment equal',sum(x['segment']==x['exact'] for x in m),'of',len(m))
print('budget span vs exact positive',sum(int(x['span'])>0 for x in b),sum(int(x['exact'])>0 for x in b))
print('greedy and prefix equal',*[sum(x[k]==x['exact'] for x in b) for k in ('greedy','prefix')])
gates=[];details=[]
for task,rule,cut in [('H','continuous-any-5',1),('U','utility-0',12),('Uplus','utility-1',12)]:
    for test in ['shared','backup','solver']:
        if task=='Uplus' and test=='backup': continue
        both=None
        ok=True
        for y in ('2025','2026'):
            full=pick(p,period=y,key=task,chain=1)
            bare=pick(p,period=y,key=task,chain=0)
            meth=pick(m,period=y,rule=rule)
            if test=='shared':
                a,ka,z,kz=full,'independent',full,'low'
            elif test=='backup':
                a,ka,z,kz=bare,'low',full,'low'
            else:
                a,ka,z,kz=meth,'strongest',meth,'exact'
            l,r=keep(a,ka),keep(z,kz)
            if test=='backup':
                ok &= l!=r
                change=wins(z,kz)^wins(a,ka)
            else:
                assert r<=l
                ok &= len(l)>len(r)
                change=wins(z,kz,cut)-wins(a,ka)
            both=change if both is None else both&change
            gates.append(dict(task=task,test=test,period=y,left=names(l),right=names(r),dropped=names(l-r),
                left_strict=len(wins(a,ka)),right_strict=len(wins(z,kz)),qualifying_pairs=pairs(change)))
            if test=='shared':
                print(task,y,len(l),len(r),names(l-r),'independent->shared')
                for chain in (1,0):
                    rows=full if chain else bare
                    if not rows:continue
                    details.append(dict(task=task,period=y,chain=chain,independent=names(keep(rows,'independent')),
                         shared=names(keep(rows,'low')),indep_wins=len(wins(rows,'independent')),shared_wins=len(wins(rows,'low')),
                         minimum_misread=pairs(wins(rows,'min_diff')-wins(rows,'low')),
                         altered_margin=sum(x['low']!=z['low'] for x,z in zip(full,rows))))
        print(test,task,'PASS' if ok and both else 'FAIL',pairs(both))
        for row in gates[-2:]:
            row.update(both=pairs(both),passed=int(bool(ok and both)))
save('gates',gates);save('factorial',details)
def oriented(rows):
    out={}
    for x in rows:
        out[x['a'],x['b']]=int(x['low'])
        out[x['b'],x['a']]=-int(x['high'])
    return out
pareto=[]
for y in ('2025','2026'):
    h,f=[oriented(pick(p,period=y,key=k,chain=1)) for k in ['H','minusF']]
    for a,b in h:
        dh,df=h[a,b],f[a,b]
        pareto.append(dict(period=y,a=a,b=b,min_hits=dh,min_false_saved=df,
                       sufficient=int(min(dh,df)>=0 and max(dh,df)>0)))
    print(y,'pareto',pairs(wins(pick(pareto,period=y),'sufficient')))
save('pareto',pareto)
# Slice the existing exact normalized polygons at b=0. Check strictness at finite c
# via the endpoint replay in verify.py.
def prior():
    path=here/'prior/p2_intersection.csv'
    with path.open(encoding='utf8') as f:rows=pick(list(csv.DictReader(f)),rate=5)
    assert len(rows)==30
    for x in rows:
        a,b=x['a'],x['b']
        vs=[list(map(Fraction,v.split(','))) for v in x['vertices'].split()]
        vs=[(i,j,k) for i,j,k in vs if j==0]
        ratio=[24*i/k for i,j,k in vs if k]
        x['closed_lo_hours']=str(min(ratio)) if ratio else ''
        x['closed_hi_hours']=('inf' if any(not k for i,j,k in vs) else str(max(ratio))) if ratio else ''
        x['min48']=min(oriented(pick(p,period=y,key='U',chain=1))[a,b] for y in ['2025','2026'])
        assert int(x['at_half'])==int(x['min48']>0)
        if x['min48']>0: print(a,b,x['closed_lo_hours'],x['closed_hi_hours'],x['min48'])
    save('prior_regions',rows)
prior()
