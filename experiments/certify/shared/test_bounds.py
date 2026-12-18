from local_bounds import span,segments,group_days,np,SimpleNamespace as Obj
from itertools import product,combinations
rng = np.random.default_rng(467)
ab = np.array(list(combinations(range(4),2))).T
cases=0
for n in range(3,11):
    for _ in range(15):
        t = Obj(names=list('abcd'),n=n,cap=int(rng.integers(1,n+1)),cuts=list(np.where(rng.random(n)<.2)[0]))
        units=[]
        for i in range(7):
            keys=sorted(rng.choice(n,int(rng.integers(1,min(n,5)+1)),replace=False))
            units.append(Obj(keys=keys,v=rng.integers(-20,21,(2**len(keys),4)),label=str(i%3)))
        vals=[]
        for x in product([0,1],repeat=n):
            if sum(x)>t.cap or sum(x[i] and (not i or i in t.cuts or not x[i-1]) for i in range(n))>2:
                continue
            s=sum(u.v[sum(x[k]<<b for b,k in enumerate(u.keys))] for u in units)
            vals.append(s[ab[0]]-s[ab[1]])
        exact=np.min(vals,0)
        for lo in [span(t,units,ab)[-1],span(t,list(group_days(units)),ab)[-1],segments(t,units,ab)]:
            assert np.all(lo<=exact),(lo,exact,t)
        cases+=len(exact)
print('exhaustive pair checks:',cases)
