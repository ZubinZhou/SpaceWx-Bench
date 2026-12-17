"""Audit focal numerical statements against public outputs, including adverse results.

Use the complete companions/ tree. Each key must match exactly one row.
The script also verifies the printed precision of the main tables. It cannot
establish the truth of prose or the availability of any historical version.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from value_tables import run, check


def verify(full, paper, dest):
    sources = {}
    entries = []
    def pick(key, **conditions):
        file = key+".csv"
        if file not in sources:
            with (full/file).open(encoding="ascii", newline="") as f:
                sources[file] = list(csv.DictReader(f, strict=True))
        hits = [(j,r) for j,r in enumerate(sources[file],2)
                if all(r[k] == str(v) for k,v in conditions.items())]
        check(len(hits)==1, (file,conditions,len(hits)))
        num, row = hits[0]
        entries.append(dict(file=file, line=num, query=conditions, values={}))
        return row
    def test(row, **values):
        for key, printed in values.items():
            n = str(printed)
            precision = len(n.partition(".")[2])
            x = float(row[key])
            check(format(x, f".{precision}f") == n, (entries[-1], key, x, n))
            entries[-1]["values"][key] = dict(actual=row[key], display=n)
    def d2(name, **query):
        return pick("refresh/results/"+name, **query)
    full_years = "1975-2025"
    base = dict(learner="tree",task="Dst",span=28)
    test(d2("metrics/differences",**base,period=full_years,first="h48_24B",second="h48"),
         delta="-2.054",low="-2.169",high="-1.936")
    test(d2("metrics/differences",**base,period=full_years,first="h48_24D",second="h48_24W"),
         delta="-0.151",low="-0.260",high="-0.045",year_low="-0.325",year_high="0.020")
    test(d2("metrics/differences",**base,period="2023-2025",first="h48_24D",second="h48_24W"),
         delta="0.476",n=8696)
    pair=dict(old=48,new=24,learner="tree")
    test(d2("metrics/strata",**pair, period=full_years,task="Dst",sample="old1_new1"),
         n=85905,D="16.590",W="16.320")
    for code,val in (("E_E","0.000810"),("E_O","0.010786"),("O_E","0.022970"),("O_O","-0.007161")):
        test(d2("diagnostics/nesting",**pair,period=full_years,sample="all",comparison=code), delta=val)
    for task,x in (("Dst","-0.022"),("Kp","-0.00346")):
        v=d2("policies/comparisons",**pair,task=task,period="1980-2025",first="state",second="pooled")
        test(v,n=133312,affected=95586,delta=x)
        check((float(v["year_high"]) < 0)==(task=="Kp"), task)
    for resample,lo,hi in (("block","0.0065","0.0284"),("year","-0.0067","0.0400")):
        test(d2("frontier/margins",**pair,span=28,period="1980-2025",policy="state",
                resample=resample),constant="0.0291",rule="0.0104",margin="0.0187",
                margin_low=lo,margin_high=hi)
    test(d2("resilience/scores",period="1997-2025",task="Dst",mask="1985-1996"),
         n=84040,W="24.372",intact="17.782",dispersed="17.813")
    test(d2("resilience/changes",period="1997-2025",task="Dst",mask="actual",first="intact",
            second="W"),delta="-0.021",low="-0.051",high="0.005")
    total = 0.
    for start,end,gap in (("O","OI","1.178"),("OI","MI","0.073"),("MI","M","-0.005"),("O","M","1.247")):
        v=d2("transfer/paths",task="Dst",learner="W",first=end,second=start,
             segment="test_b",gate=45,extra_hours=0)
        test(v,n=6983,delta=gap)
        total+=float(v["delta"])*(-1 if start=="O" and end=="M" else 1)
    check(abs(total)<1e-9,"Matched-support path")
    for task,expected in (("D4","0.0151"),("D5","-0.00037")):
        for effect in ("total","late","scheduled"):
            v=pick("updates/outputs/increment/effects",period="2023-25",task=task,old=2,new=3,
                   clock="wmo_0",effect=effect)
            if effect=="scheduled":
                test(v,changed=0,delta=0)
            else:
                test(v,delta=expected)
    def radio(file, **filters):
        return pick("radio/results/"+file+"/contrasts",**filters)
    for era,study,comparison,gap,lo,hi in (
            ("2023-25","original","original","-3.334","-4.226","-2.466"),
            ("2023-25","available","current","0.825","0.189","1.408"),
            ("2026","available","current","-0.377","-0.956","0.261")):
        test(radio("info", era=era,study=study,lead=21,first="combined",second=comparison,
                   sample="all"),delta=gap,low28=lo,high28=hi)
    for model,x,z in (("tree","11.325","-0.236"),("ridge","10.587","-0.211")):
        test(radio("scores", era="2023-25",study="inputs",lead=24,sample="all",first=model+"_both",
                   second=model+"_weekly"),mae_first=x,delta=z)
    test(radio("before", era="2023-25",study="opening_inputs",lead=24,sample="full",
               first="tree_both",second="tree_weekly"),delta="-0.178",low28="-0.330",high28="-0.030")
    test(pick("arrival/results/summary",task="D6",clock="rsga-21",period="2023-25"),delta="0.493")
    intervals = {
        ("2023-25",28):[("-1.60","-0.15"),("-1.93","0.37")],
        ("2023-25",56):[("-1.65","-0.09"),("-1.73","0.16")],
        ("2026",28):[("-2.35","-0.19"),("-2.39","0.45")],
        ("2026",56):[("-2.01","-0.54"),("-2.16","0.21")],
    }
    for p,change,count in (("2023-25","-0.872",82),("2026","-1.273",53)):
        test(pick("arrival/results/summary",task="D6-half",clock="rsga-69",period=p),
             delta=change,reverse_files=count,file_flip=3542)
        for span in (28,56):
            for control in ("obs","trend"):
                z=pick("arrival/alternatives/simultaneous",period=p,lead=69,
                       control=control,span=span)
                check(float(z["joint_low"])<0 and (float(z["joint_high"])<0)==(control=="obs"),control)
                a,b = intervals[p,span][int(control=="trend")]
                test(z,joint_low=a,joint_high=b)
    tables={}
    out=dest.with_suffix(".tables")
    run(full,out,plots=False)
    main=(paper/"main.tex").read_text(encoding="utf8")
    for p in out.glob("value-*.tex"):
        b=p.read_bytes()
        check((paper/p.name).read_bytes()==b and main.count("\\input{"+p.name+"}")==1,p.name)
        tables[p.name]=sha256(b).hexdigest()
    result=dict(records=entries,files={s:sha256((full/s).read_bytes()).hexdigest() for s in sources},
                generated=tables,displayed=sum(len(v["values"]) for v in entries))
    with dest.open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(len(entries), "record checks",result["displayed"],"field checks",len(tables),"LaTeX tables")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("companions","paper","out"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    verify(a.companions,a.paper,a.out)
