"""Recheck conclusions without invoking either exact optimizer."""
from audit import *
from fractions import Fraction

def table(name):
    with (here/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
def mask(s):return tuple(map(int,s.split()))
def pick(rows,**kw):return [x for x in rows if all(x[k]==v for k,v in kw.items())]
def orient(t,rows):
    return np.array([(t.names.index(x['a']),t.names.index(x['b'])) for x in rows]).T
def replay_protocols(t,rows):
    for chain in [0,1]:
        play=player(t,chain)
        for r in pick(rows,period=t.period,chain=str(chain)):
            i,j=t.names.index(r['a']),t.names.index(r['b'])
            def read_score(field):
                return score(play(mask(r[field+'_ids'])),r['key'])
            for key in ['low','high']:
                x=read_score(key)
                assert x[i]-x[j]==int(r[key])
            assert read_score('minA')[i]==int(r['soloA'])
            assert read_score('minB')[j]==int(r['soloB'])
            assert read_score('maxB')[j]==int(r['maxB'])
            assert int(r['independent'])==int(r['soloA'])-int(r['maxB'])
    return len(pick(rows,period=t.period))*5

def main():
    assert __debug__
    meth=table('methods');raw=read('pairs')+read('sensitivity')+read('utility')
    compared=0; replayed=0; bounds=[]; proof=[]
    prior=[r for r in table('prior_regions') if int(r['min48'])>0]
    assert len(prior)==3
    for rate,join,first in [(5,0,False),(5,0,True),(5,7,False),(5,7,True),(1,0,False),(10,0,False)]:
        for t in kp(rate=rate,join=join,first=first):
            rules=[('H',t.rule)]
            if t.rule=='continuous-any-5':
                rules += [('U','utility-0'),('Uplus','utility-1')]
                replayed+=replay_protocols(t,table('protocols'))
                h,f=scoring(t,True)
                # Check finite boundaries from existing exact closed regions by
                # certified nonnegative segment bound and actual tie witnesses.
                for row in prior:
                    for k in ['closed_lo_hours','closed_hi_hours']:
                        if row[k]=='inf':continue
                        c=Fraction(row[k]); a,b=row['a'],row['b']
                        ab=orient(t,[row])
                        units=[Obj(keys=u.keys,v=u.v*weight) for group,weight in
                               [(h,c.numerator),(f,c.denominator)] for u in group]
                        val=segments(t,units,ab)[0]
                        assert val>=0
                        bounds.append(dict(period=t.period,a=a,b=b,c=str(c),lower_num=val,den=c.denominator))
            for key,rule in rules:
                rows=pick(raw,period=t.period,rule=rule)
                units=t.units if key=='H' else objective(h,f,t,key)
                result=segments(t,units,orient(t,rows))
                for r,v in zip(rows,result):
                    x=mask(r['low_ids']);check(t,x)
                    z=t.events.replay(x)
                    def value(n):
                        a=z[n]
                        if key=='H':return a['all']
                        return 48*(a['all']+int(key=='Uplus')*a['strong'])-a['false']
                    diff=value(r['a'])-value(r['b'])
                    q,=pick(meth,period=t.period,rule=rule,a=r['a'],b=r['b'])
                    assert diff==v==int(r['low'])==int(q['segment'])==int(q['exact'])
                    proof.append(dict(period=t.period,rule=rule,a=r['a'],b=r['b'],lower=v,
                            witness_score=diff,ids=r['low_ids']))
                    compared+=1
    assert compared==240 and replayed==900
    # A stored support plane or either exact utility witness must attain each finite endpoint.
    path=here/'prior/p2_support.csv'
    with path.open(encoding='utf8') as stream: prior_support=list(csv.DictReader(stream))
    for t in kp():
        for r in pick(bounds,period=t.period):
            c=Fraction(r['c']);a,b=r['a'],r['b']
            r['tie']=0;r['tie_ids']=''
            for x in pick(prior_support,year=t.period[2:],rate='5',a=a,b=b):
                if c*int(x['hits'])!=int(x['hours']):continue
                m=mask(x['ids']);check(t,m)
                z=t.events.replay(m)
                assert c*(z[a]['all']-z[b]['all'])==z[a]['false']-z[b]['false']
                assert int(r['lower_num'])==0
                r.update(tie=1,tie_ids=x['ids']);break
    for r in bounds:
        assert any(x['tie'] for x in pick(bounds,a=r['a'],b=r['b'],c=r['c']))
    save('endpoints',bounds);save('certificates',proof)
    print('240 segment bounds attained by published lists, 900 protocol replays, 5 finite pooled boundaries verified')
if __name__=='__main__':main()
