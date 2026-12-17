"""Sharp delay bounds on frozen D6 increments. Offline. See arrival.md."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from zipfile import ZipFile

KIT = "e596cb1de71e3d4c1177fbc6e8976f9030fbcdae5619ab406727dcc2662283e7"
NOTE = "8d1befc1b87c9709eb0c11f0f97fa66b4490763b8f8b1ea99c1920bc9738165a"
CAP = 10800
CUTS = (0, 900, 1800, 3000, 3600, CAP)
SCALE = 10**10
N = 1004
HS = (21,45,69)


def check(test, message):
    if not test:
        raise ValueError(message)


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def units(s):
    v = Decimal(str(s))*SCALE
    check(int(v) == v, "Lost digits")
    return int(v)


def write(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def specifications():
    from stress_radio import OTHER, CHECKS, PRIMARY, name
    specs = {name(h,a,b):[(h,a,b)] for h,a,b in OTHER+PRIMARY+CHECKS}
    check(len(specs)==56, "Contrast list")
    for code in ("H","P","G","Q","S","f"):
        expanded = []
        for h in HS:
            base = {"P":"H","Q":"G"}.get(code,code) if h==69 else code
            expanded.append((h,"f","x") if code=="f" else (h,base+"_plus",base))
        specs["all_"+code] = expanded
    return specs


def possible(slack, cap):
    return [frozenset(k for k,on in zip(slack,bits,strict=True) if on)
            for bits in product((False,True), repeat=len(slack))
            if all(not on or slack[k] < cap for k,on in zip(slack,bits,strict=True))]


def panels(experiments, spec):
    """Replay all attainable data states. Only afterwards join the fixed targets."""
    from supply import catalog, construct, labels
    from estimate import issue
    from translate import forecasts
    from locked import index, load, KEY
    data = experiments/"increment/data/radio"
    radio = experiments/"radio/data"
    models = load(data/"estimates.json")
    offset = load(data/"offsets.json")
    sealed = index(data/"predictions.csv",KEY)
    trans = index(data/"translated.csv",KEY)
    check(set(sealed)==set(trans) and len(sealed)==N*3, "Public panel")
    docs = catalog(radio)
    bydate = defaultdict(list)
    for key in sorted(sealed):
        bydate[key[2]].append(key)
    releases = {v["name"]:datetime.fromisoformat(v["release"]) for v in docs.values()}
    ambiguous = {}
    pairs = defaultdict(int)
    states = {}
    changed = []
    roles = defaultdict(set)
    for deadline,keys in sorted(bydate.items()):
        t = datetime.fromisoformat(deadline)
        slacks = {k:int((t-x).total_seconds()) for k,x in releases.items()}
        slack = {k:v for k,v in slacks.items() if 0<=v<CAP}
        check(not set(ambiguous).intersection(slack), "File ambiguous at two deadlines")
        ambiguous.update(slack)
        states[deadline] = (slack,{})
        for lost in possible(slack,CAP):
            offered = {k:d for k,d in docs.items() if d["name"] not in lost}
            arm = {}
            for key in keys:
                when,lead,_ = key
                h = int(lead)
                tag = when[:4]+"-"+lead
                sample, trace = construct(offered,datetime.fromisoformat(when).date(),h)
                check(tuple(str(sample[s]) for s in KEY)==key, "Changed key")
                if not lost:
                    pairs[h] += sample["pair"]
                    for role,item in trace.items():
                        if item in slack:
                            roles[item].add(role)
                if not sample["pair"]:
                    values = {k:sample["x"] for k in ("x","f","half",*models[tag],*offset[tag])}
                else:
                    row = {k:str(v) for k,v in sample.items()}
                    values = issue([row],models[tag],h)[0] | forecasts([row],offset[tag])[0]
                v = {k:units(format(x,".10f")) for k,x in values.items() if k not in KEY}
                v["trend"] = (2*int(sample["x"])-int(sample["lag"+str((h+3)//24)])
                              *int(sample["pair"]))*SCALE//2
                if not lost:
                    raw = {k:units(x) for k,x in (sealed[key]|trans[key]).items() if k not in KEY}
                    check(set(raw)==set(v)-{"trend"}, "Model menu")
                    check(max(abs(raw[k]-v[k]) for k in raw)<=1, "Base prediction differs")
                    v.update(raw)
                elif sample["pair"]:
                    # Re-evaluate the historical lags and older guidance when their file is withheld.
                    changed.append(dict(decision=deadline,lost="|".join(sorted(lost)),lead=h,
                                        target=when,**{k:str(Decimal(v[k])/SCALE) for k in sorted(v)}))
                check(h not in arm, "Two predictions at a lead")
                arm[h] = (when,v)
            states[deadline][1][lost] = arm
    check(dict(pairs)=={h:983 for h in HS}, "Different schedule")
    truth = labels(radio)
    items = {k:[] for k in spec}
    for deadline,(slack,options) in states.items():
        for key,fields in spec.items():
            panel = {}
            for lost,arm in options.items():
                gap = 0
                for h,a,b in fields:
                    if h in arm:
                        when,v = arm[h]
                        y = int(truth[when]["observed"])*SCALE
                        gap += abs(v[a]-y)-abs(v[b]-y)
                panel[lost] = gap
            items[key].append((slack,panel))
    mult = [(k,v) for k,v in roles.items() if any(x.startswith(("lag","rot","old")) for x in v)]
    check(len(mult)==1 and ambiguous[mult[0][0]]==10141 and len(changed)==3, "Historical issue")
    record = dict(decisions=len(states), scheduled=N*3, pairs=dict(pairs),
                  ambiguous_files=len(ambiguous), historical=mult[0][0],
                  roles=sorted(mult[0][1]), slack=ambiguous[mult[0][0]])
    return items, record, changed


def options_at(group, cap):
    slack, values = group
    removed = frozenset(k for k,x in slack.items() if x<cap)
    possible_values = [v for a,v in values.items() if a<=removed]
    return (min(possible_values),max(possible_values),values[removed],len(removed))


def exact_curve(items):
    # Only dates containing a file that just became removable need re-evaluation.
    switch = defaultdict(set)
    for t,(s,_) in enumerate(items):
        for v in s.values():
            switch[v+1].add(t)
    total = sum(g[frozenset()] for _,g in items)
    iso = [(g[frozenset()],)*3+(0,) for _,g in items]
    scores = (total,total,total,0)
    curve = {}
    for cap in sorted(set(switch).union(CUTS)):
        for i in sorted(switch.get(cap,[])):
            new = options_at(items[i],cap)
            scores = tuple(x+y-z for x,y,z in zip(scores,new,iso[i],strict=True))
            iso[i] = new
        curve[cap] = scores
        check(scores[0]<=scores[2]<=scores[1] and scores[0]<=total<=scores[1], "Envelope")
    return curve


def minimum(items, cap, baseline):
    """Best adverse change for each attainable cost. Keep a witnessing set."""
    direction = 1 if baseline<0 else -1
    best = {0:(0,())}
    for slack,values in items:
        if not slack:
            continue
        origin = values[frozenset()]
        choices = [(direction*(v-origin),tuple(sorted(s))) for s,v in values.items()
                   if all(slack[f]<cap for f in s) and direction*(v-origin)>0]
        if not choices:
            continue
        nxt = best.copy()
        for c,(prev,files) in best.items():
            for adv,more in choices:
                cost = c+len(more)
                if cost not in nxt or prev+adv>nxt[cost][0]:
                    nxt[cost] = prev+adv,files+more
        # Keep only undominated improvements up to the first strict reversal.
        best = {}
        last = -1
        for c in sorted(nxt):
            if nxt[c][0]>last:
                best[c] = nxt[c]
                last = nxt[c][0]
                if last>abs(baseline):
                    break
    first = min(c for c,(x,_) in best.items() if x>abs(baseline))
    chosen = frozenset(best[first][1])
    result = sum(v[chosen.intersection(s)] for s,v in items)
    check(len(chosen)==first and baseline*result<0, "Infeasible witness")
    return first,sorted(chosen),result


def summaries(items,spec):
    from score_radio import name
    data = []
    curves = []
    witnesses = []
    all_curves = {k:exact_curve(groups) for k,groups in items.items()}
    for k,curve in all_curves.items():
        legs = spec[k]
        n = N*len(legs)
        baseline = curve[0][0]
        check(baseline!=0, "Initial tie")

        def unit(x):
            return format(Decimal(x)/(n*SCALE),".10f")

        def first(which, strict):
            for cap,(lo,hi,one,_) in curve.items():
                gap = one if which=="common" else (lo if baseline>0 else hi)
                if baseline*gap<0 or (not strict and gap==0):
                    return cap
            return ""

        first_rev = first("individual",True)
        row = dict(contrast=k,n=n,estimate=unit(baseline),first_nonstrict=first("individual",False),
                   first_strict=first_rev,uniform_nonstrict=first("common",False),
                   uniform_strict=first("common",True))
        for at,b in (("first",first_rev),("cap",CAP)):
            row["files_"+at] = ""
            if first_rev!="":
                cost,ids,new = minimum(items[k],b,baseline)
                row["files_"+at] = cost
                witnesses.append(dict(contrast=k,level=at,seconds=b,cost=cost,reverse=unit(new),
                                      files="|".join(ids)))
        for cap,(lo,hi,common,m) in curve.items():
            low = sum(all_curves[name(*part)][cap][0] for part in legs)
            high = sum(all_curves[name(*part)][cap][1] for part in legs)
            check(low<=lo<=hi<=high, "Inconsistent shared timing")
            curves.append(dict(contrast=k,n=n,cap=cap,removable=m,lower=unit(lo),upper=unit(hi),
                               common=unit(common),independent_lower=unit(low),independent_upper=unit(high)))
            if cap in CUTS[1:]:
                for code,x in (("lower",lo),("upper",hi),("common",common)):
                    row[f"{code}_{cap}"] = unit(x)
        data.append(row)
    return data,curves,witnesses


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("increment_zip",type=Path)
    p.add_argument("extracted",type=Path,help="Already unpacked original increment ZIP.")
    p.add_argument("out",type=Path)
    args = p.parse_args()
    check(digest(Path(__file__).with_name("arrival.md"))==NOTE, "Scope mismatch")
    check(digest(args.increment_zip)==KIT, "Expected the original increment ZIP")
    root = args.extracted.resolve()
    with ZipFile(args.increment_zip) as archive:
        names = set(archive.namelist())
        check(names=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()},
              "Unexpected files in the increment source tree. Use a clean directory and python -B.")
        for k in names:
            check((root/k).resolve().is_relative_to(root) and archive.read(k)==(root/k).read_bytes(),
                  "Mismatched extracted source "+k)
    sys.path.insert(0,str(root/"experiments/increment"))
    spec = specifications()
    items,record,changed = panels(root/"experiments",spec)
    data,curves,witness = summaries(items,spec)
    record.update(kit=KIT,plan=NOTE,code=digest(Path(__file__)),tables={})
    args.out.mkdir(parents=True,exist_ok=False)
    for k,rows in [("bounds",data),("changes",curves),("examples",witness),("older",changed)]:
        path = args.out/(k+".csv")
        write(path,rows)
        record["tables"][k] = {"rows":len(rows),"sha256":digest(path)}
    (args.out/"arrival.json").write_bytes((json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    print("Cases",record["scheduled"],"comparisons",len(data),"points",len(curves))


if __name__=="__main__":
    main()
