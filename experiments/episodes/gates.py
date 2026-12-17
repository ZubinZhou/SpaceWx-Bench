"""Post hoc. Can a strict decision be made before solving the shared problem?"""
from pathlib import Path
from fractions import Fraction
import sys
from outages import need
from feeds import table,rows


def main(inp,out):
    data=[]
    for r in rows(inp/'curves.csv'):
        if r['sample']!='scheduled' or r['rate'] in ('0','probe'):
            continue
        den=int(r['denominator'])
        lo,hi,exact,linear=(Fraction(int(r[k+'_num']),den)
                for k in ('separate','replay_additive','shared','additive'))
        need(lo<=exact<=hi,'bounds')
        for limit in [0,25,50]:
            t=Fraction(limit,100)
            case='pass' if lo>t else 'fail' if hi<=t else 'open'
            verdict='pass' if exact>t else 'fail'
            need(case=='open' or case==verdict,'shortcut')
            data.append(dict(key=r['key'],task=r['task'],policy=r['policy'],period=r['period'],
                        clock=r['clock'],adjacency=r['adjacency'],rate=r['rate'],segments=r['segments'],
                        required=float(t),decision=verdict,screen=case,
                        separate_wrong=int(lo<=t<exact),additive_wrong=int((linear>t)!=(exact>t))))
    need(len(data)==1710,'gate grid')
    table(out/'gates.csv',data)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
