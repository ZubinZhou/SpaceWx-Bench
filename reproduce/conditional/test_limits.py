"""Tiny, exhaustive tests of delays, coupled decisions and strict reversal."""
from itertools import product
from pathlib import Path
import random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from report_limits import exact_curve, minimum, CAP


def tests():
    rng = random.Random(20261214)
    compared = extrema = costs = exact = 0
    for _ in range(100):
        items = []
        for day,n in enumerate((1,2,3,1)):
            files = [str(day)+"_"+str(i) for i in range(n)]
            slack = {k:rng.choice([0,1,3,5,900,3541,CAP-1]) for k in files}
            scores = {}
            for outcomes in product([False,True], repeat=n):
                subset = frozenset(k for k,x in zip(files,outcomes,strict=True) if x)
                scores[subset] = rng.randint(-8,8)
            items.append((slack,scores))
        curve = exact_curve(items)
        universe = [(k,v) for sl,_ in items for k,v in sl.items()]
        nominal = curve[0][0]
        for cap,(lo,hi,common,count) in curve.items():
            available = [k for k,v in universe if v<cap]
            def evaluate(mask):
                return sum(options[frozenset(k for k in times if k in mask)] for times,options in items)
            values = []
            for bits in product([0,1], repeat=len(available)):
                gone = {k for k,b in zip(available,bits,strict=True) if b}
                values.append((evaluate(gone),len(gone)))
            if (min(s for s,_ in values),max(s for s,_ in values),evaluate(available),len(available)) != (
                    lo,hi,common,count):
                raise ValueError("Wrong attainable set")
            extrema+=1
            compared+=len(values)
            if any(s==0 for s,c in values):
                exact+=1
            reversals = [c for s,c in values if s*nominal<0]
            if reversals:
                cost,chosen,val = minimum(items,cap,nominal)
                if cost!=min(reversals) or evaluate(chosen)!=val or val*nominal>=0:
                    raise ValueError("Wrong minimum")
                costs+=1
    if not exact or not costs:
        raise ValueError("Unexercised test")
    print("Synthetic patterns",compared,"envelopes",extrema,"with ties",exact,"strict minima",costs)


if __name__=="__main__":
    tests()
