"""Two independent recurrences, cuts, long chains and disconnected triggers."""
from intervals import *
from shared import solve, Problem
from random import Random
from itertools import combinations

def check():
    rng=Random(1561)
    cases=0
    for rep in range(180):
        n=2+rep%9
        cut={j for j in range(1,n) if rng.random()<.25}
        ts={(i,j):rng.randint(-18,20) for i in range(n) for j in range(i,n)
            if j-i<=6 and not any(x in cut for x in range(i+1,j+1))}
        p=Problem(tuple(map(str,range(n))),17,{tuple(range(i,j+1)):v for (i,j),v in ts.items()})
        ks=list(range(n+1))
        a=intervals(p,ks,[0,1,2,3,4],cut)
        b=constrained(p,ks,[0,1,2,3,4],cut)
        assert {k:v[0] for k,v in a.items()}=={k:v[0] for k,v in b.items()}
        free=intervals(p,ks,cuts=cut,unrestricted=True)
        assert all(free[k,'free'][0]==v[0] for k,v in solve(p,ks).items())
        cases+=len(a)
    p=Problem(('a','b','c'),1,{(0,2):2})
    assert disconnected(p,2)==[(0,2)]
    assert minimize(p,[2])[2,2][0]==-1
    assert minimize(p,[2])[2,1][0]==1
    q=Problem(('a','b','c'),1,{(0,1):2})
    assert disconnected(q,2,{1})==[(0,1)]
    assert minimize(q,[2],cuts={1})[2,1][0]==1
    for t in (p,q):
        try:
            intervals(t,[2],cuts={1})
        except ValueError:
            continue
        raise AssertionError('unrecognized interaction')
    deep=Problem(tuple('r'+str(j) for j in range(40)),8,{tuple(range(30)):11})
    assert minimize(deep,[29,30])[30,1][0]==-3
    print(cases,'comparisons, exact totals on 180 families and span 29 control.')

if __name__=='__main__':
    check()
