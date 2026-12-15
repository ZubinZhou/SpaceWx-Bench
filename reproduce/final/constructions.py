"""Finite checks of the two-lead arguments. The proofs in the paper cover all sizes."""
from itertools import product, combinations_with_replacement
from fractions import Fraction
import json


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def examine(rows):
    # Common verifying value zero. Timely pair is (0.5+d/(2M), 0.5).
    # Losing either lead's input means that both services fall back on that date.
    m = max(abs(x) for pair in rows for x in pair)
    for pair in rows:
        for x in pair:
            value = Fraction(1,2) + Fraction(x,2*m)
            require(0 <= value <= 1 and 2*m*(abs(value)-Fraction(1,2)) == x, "MAE")
    require(all(sum(v)<0 for v in zip(*rows)), "Negative signs")
    single = [None, None]
    joint = None
    tested = masks = 0
    for kept in product((False,True),repeat=len(rows)):
        n = len(rows)-sum(kept)
        a,b = (sum(x for x,r in zip(col,kept) if r) for col in zip(*rows))
        for i,x in enumerate((a,b)):
            if x>0 and (single[i] is None or n<single[i]):
                single[i] = n
        if a>0 and b>0:
            masks += 1
            joint = n if joint is None else min(joint,n)
        tested += 1
    return single, joint, tested, masks


def check():
    masks = feasible = impossible = 0
    for r in range(2,13):
        v = [(-r,r),(r,-r),(1,1)] + [(-1,-1)]*r
        one, both, searched, _ = examine(v)
        require(one==[1,1] and both==r,"Separation")
        masks += searched
    for n in range(1,6):
        for a in combinations_with_replacement(range(1,5),n):
            sums = [0]
            for z in a:
                sums += [k+z for k in sums]
            for b in range(1,sum(a)+2):
                m = 2*(sum(a)+b)+2
                v = [(2*z,-2*z) for z in a] + [(1-2*b,1+2*b),(-m,-m)]
                one, both, searched, count = examine(v)
                require(None not in one and (both is None)==(b not in sums)
                        and count==sums.count(b), "Subset encoding")
                feasible += int(both is not None)
                impossible += int(both is None)
                masks += searched
    return dict(separations=11,subset_yes=feasible,subset_no=impossible,patterns=masks)


if __name__ == "__main__":
    print(json.dumps(check(),sort_keys=True))
