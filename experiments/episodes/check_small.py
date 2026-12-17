"""Exhaust every admissible set on small calendars, including holes and negative terms."""
from itertools import combinations
import random
from outages import constrained, Problem, audit

def test():
    rnd=random.Random(42578)
    examined=0
    for i in range(240):
        n=2+i%8
        coef={}
        for end in range(n):
            for _ in range(5):
                term=tuple([v for v in range(max(end-i%5,0),end) if rnd.randrange(2)]+[end])
                coef[term]=rnd.randint(-12,12)
        cuts={j for j in range(1,n) if rnd.randrange(5)==0}
        problem=Problem(tuple(map(str,range(n))),rnd.randrange(-20,21),coef)
        full=constrained(problem,list(range(n+1)),list(range(5)),cuts)
        expected={}
        for bits in range(2**n):
            lost=[j for j in range(n) if bits & (1<<j)]
            b=sum(int(j in lost and (j-1 not in lost or j in cuts)) for j in range(n))
            examined+=1
            g=problem.value(lost)
            for k in range(len(lost),n+1):
                for r in range(b,5):
                    expected[k,r]=min(expected.get((k,r),g),g)
        assert all(full[k][0]==v for k,v in expected.items()) and len(full)==len(expected)
    A='2024-02-01T00:00Z'
    B='2024-02-01T12:00Z'
    C='2024-02-02T00:00Z'
    V=[('a',A,A),('b',B,B)]
    U=[('1',B,[('b',8),('a',4)],0),('2',C,[('b',3)],0)]
    assert audit(V,U,1,1,4)==dict(nominal=11,minimum=4,passed=False,lost=['b'],runs=1)
    assert audit(V,U,2,1)['minimum']==0
    bad=[(V+[V[0]],U),(V[::-1],U),(V,U+[U[0]]),(V,[('x',B,[('b',1),('b',1)],0)]),
         (V,[('x',A,[('b',1)],0)]),(V,[('x',B,[('z',1)],0)]),
         ([V[0],('b',B,C)],U),(V,[('x','2024-02-02',[('a',1)],0)])]
    for versions,uses in bad:
        try:
            audit(versions,uses,1,1)
        except ValueError:
            continue
        raise AssertionError('admitted invalid version or use')
    print('Checked 240 signed calendars,',examined,'sets and',len(bad),'invalid inputs.')

if __name__=='__main__':
    test()
