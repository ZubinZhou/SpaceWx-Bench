"""Independent check of both fixed streaming examples, four costs and edition counts.

This route uses no numerical solver, no cached forecasts and no helper from the
joint or streaming packages. It also examines intermediate DAYIND transmissions.
"""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
from io import TextIOWrapper
from itertools import accumulate
import json
from pathlib import Path
from zipfile import ZipFile
import sys

HERE = Path(__file__).resolve().parent
UNIT = 500_000_000_000
START = date(2024, 1, 1)
END = date(2026, 9, 30)
HOURS = (21, 45, 69)
DAY = timedelta(days=1)
INPUTS = "dc1584058b0de9c8348a4919071e4834327824bc9e4a19c741a57a42b31191e7"


def require(value, name):
    if not value:
        raise ValueError(name)


def decision_days():
    for k in range(-3, (END - START).days):
        yield START + k*DAY


def rows(z, name):
    with z.open(name + ".csv") as f:
        yield from csv.DictReader(TextIOWrapper(f, encoding="utf-8", newline=""))


def issue(z):
    time = datetime.fromisoformat
    meta = {r["doc"]: r for r in rows(z,"documents")
            if r["kind"] == "RSGA" and r["status"] == "ready"}
    reports = {}
    for obs in rows(z, "report"):
        if obs["doc"] not in meta or obs["status"] != "ready":
            continue
        info = meta[obs["doc"]]
        origin = date.fromisoformat(obs["date"])
        at = max(time(info["archive_utc"]), time(info["issued_utc"]) + timedelta(seconds=59))
        require(time(obs["release"]) == at and str(origin) == info["origin"]
                and origin not in reports, "Report clock")
        reports[origin] = (at, obs["doc"], int(obs["flux"]))
    numbers = {(r["doc"], date.fromisoformat(r["date"])): int(r["flux"])
               for r in rows(z,"values") if r["doc"] in meta and int(r["flux"] or "0") > 0}
    cases, ids = {}, {}
    for day in decision_days():
        at = time(f"{day}T23:00:00Z")
        active = {}
        for j in range(8):
            item = reports.get(day-j*DAY)
            if item and item[0] <= at:
                if item[0] + timedelta(seconds=3542) > at:
                    require(j == 0, "Old input affected")
                    ids[day] = item[1]
                active[j] = item[1:]
        for k, h in enumerate(HOURS, 1):
            t = day + k*DAY
            if not START <= t <= END:
                continue
            x = next((item[1] for j, item in active.items() if j),100)
            plus = prev = 0
            if 0 in active and (active[0][0],t) in numbers:
                doc, x = active[0]
                require(ids.get(day) == doc, "Current pair")
                plus = numbers[doc,t] - x
                prev = next((numbers[active[j][0],t]-x for j in (1,2)
                             if j in active and (active[j][0],t) in numbers),0)
            else:
                require(day not in ids, "Expected zero fallback")
            cases[t,h] = (day, x, prev, plus)
    require(len(cases) == 3012 and len(set(ids.values())) == len(ids) == 985,"Coverage")
    return cases, ids, reports


def editions(z, labels, reports):
    stamps = {}
    for rec in rows(z, "documents"):
        if rec["status"] == "ready" and rec["kind"] == "DAYIND":
            stamps[rec["doc"]] = (rec["issued_utc"],rec["archive_utc"])
    data = defaultdict(dict)
    for rec in rows(z, "values"):
        file = rec["doc"]
        t = date.fromisoformat(rec["date"])
        if file not in stamps or not START <= t <= END-3*DAY or int(rec["flux"] or "0") <= 0:
            continue
        if all(f"{t}T20:00:00Z" <= when and when[:-3]+"59Z" <= f"{t + 2*DAY}T20:00:00Z"
               for when in stamps[file]):
            require(file not in data[t], "Duplicate")
            data[t][file] = int(rec["flux"])
    counts = Counter(map(len,data.values()))
    require(all(len(set(v.values())) == 1 for v in data.values()), "Retained values differ")
    agree = Counter()
    for t, copies in data.items():
        if t in reports:
            a, b, c = labels[t], reports[t][2], next(iter(copies.values()))
            key = "all" if a == b == c else "index_report" if b == c else "index_dsd" if a == c else "other"
            agree[key] += 1
    return dict(days=len(data), distinct=len(data)-counts[1], fields=sum(map(len,data.values())),
                copies={str(n):v for n,v in counts.items()}, common=sum(agree.values()), agreement=dict(agree))


def shared_bulletins(z):
    # Direct reading of the two NCEI days with two susceptible reports.
    slot = {}
    parse = datetime.fromisoformat
    for r in rows(z, "messages"):
        if r["archive"] == "ncei" and r["status"] == "retained":
            s = parse(r["scheduled_utc"])
            require(s not in slot, "Slot")
            slot[s] = (max(parse(r["issued_utc"])+timedelta(seconds=59),parse(r["stamp_utc"])),r)
    checks = []
    first = date(2023,1,1)
    for i in range((END-first).days+1):
        t = first+i*DAY
        clock = parse(f"{t-DAY}T12:35:00Z")
        items = []
        for back in range(4):
            s = clock - timedelta(hours=12*back,minutes=5)
            if s not in slot or slot[s][0] > clock:
                continue
            at, form = slot[s]
            room = int((clock-at).total_seconds())
            fields = [f"kp{k:02d}" for k in range(0,24,3)]+["r3"]
            nums = [int(form["d"+str((t-s.date()).days)+"_"+k]) for k in fields]
            items.append((back,room+1,nums,form["issued_utc"]))
        if sum(r[1]<=10800 for r in items)>1:
            require([r[0] for r in items][:3]==[0,1,2] and items[2][1]>10800,"Two susceptible")
            checks.append((str(t),items))
    require(len(checks)==2, "Check all coupled days")
    result = []
    for t,items in checks:
        base = [int(r["kp_thirds"]) for r in rows(z,"kp" if t<"2026" else "kp26")
                if r["target_utc"].startswith(t)]
        peak, = (100*int(r["flux"]) for r in rows(z,"flare") if r["target_utc"].startswith(t))
        def losses(report):
            v = report[2]
            return sum(abs(x-y) for x,y in zip(v[:8],base,strict=True)), (peak-v[8])**2
        a,b,c = items[:3]
        require(a[2] == b[2], "Originally matched")
        gap = [x-y for x,y in zip(losses(a),losses(c),strict=True)]
        result.append(dict(target=t,printed=b[3],delay=b[1],gap_thirds_percent2=gap))
    return result


def prove(table, mode, cert):
    columns = list(zip(*table.values(), strict=True))
    nominal = [sum(x) for x in columns]
    signs = [1 if x>0 else -1 for x in nominal]
    delta = {name: [s*x for s,x in zip(signs, values, strict=True)] for name,values in table.items()}
    # A vulnerable remaining file can leave its helpful contribution or remove
    # its adverse one. Pinning it can help by no more than its positive part.
    if mode == "protect":
        delta = {name:[max(0,x) for x in row] for name,row in delta.items()}
        need = [sum(col)-abs(m)+1 for col,m in zip(zip(*delta.values()),nominal,strict=True)]
    else:
        need = [abs(x)+1 for x in nominal]
    chosen = cert["witness"]
    require(len(set(chosen)) == len(chosen) and set(chosen) <= set(table), "Witness")
    attained = [sum(delta[k][j] for k in chosen) for j in range(3)]
    require(all(a>=b for a,b in zip(attained,need,strict=True)), "Infeasible witness")
    weights = cert["exclude"]["weights"]
    require(len(weights) == 3 and all(type(x) is int and x>=0 for x in weights), "Weights")
    def weighted(g):
        return sum(a*b for a,b in zip(g,weights,strict=True))
    best = sorted((max(0,weighted(g)) for g in delta.values()),reverse=True)
    limit = sum(best[:len(chosen)-1])
    require(limit < weighted(need), "Exclusion failed")
    separate = []
    for col, target in zip(zip(*delta.values()),need,strict=True):
        prefix = accumulate(sorted(col, reverse=True), initial=0)
        separate.append(next(j for j,y in enumerate(prefix) if y>=target))
    return dict(separate=separate, minimum=len(chosen), required=need, achieved=attained,
                weights=weights, lower=weighted(need), ceiling=limit)


def inspect(source, compare=None):
    require(sha256(source.read_bytes()).hexdigest() == INPUTS,"Archive")
    with ZipFile(source) as z:
        cases, ids, reports = issue(z)
        labels = {date.fromisoformat(r["date"]):int(r["flux"]) for r in rows(z,"daily")
                  if r["primary"] == "1" and r["date"] >= str(START)}
        require(len(labels) == 1004,"Dates")
        result = dict(editions=editions(z,labels,reports),bulletins=shared_bulletins(z))
    for option in ("prior","history"):
        vectors = {key:[0,0,0] for key in ids.values()}
        for (t, h),(day,x,old,step) in cases.items():
            if day not in ids:
                continue
            # Evaluate in quarter sfu, prove divisibility, then use half sfu.
            error4 = 4*(x-labels[t])+(old if option=="prior" else 0)
            delta = abs(error4+2*step)-abs(error4)
            require(delta % 2 == 0, "Not on the half-unit grid")
            vectors[ids[day]][HOURS.index(h)] = delta//2
        states = []
        for day in decision_days():
            row = [0,0,0] if day not in ids else [x*UNIT for x in vectors[ids[day]]]
            choices = [dict(late=[],loss_sums=row)]
            if day in ids:
                choices.append(dict(late=[ids[day]],loss_sums=[0,0,0]))
            states.append(dict(id=str(day),states=choices))
        obj = dict(names=[f"plus_minus_base_{h}" for h in HOURS],episodes=states)
        raw = (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
        identity = sha256(raw).hexdigest()
        if compare is not None:
            require(raw == (compare/option/"case.json").read_bytes(), "All decisions must agree")
        result[option] = dict(case=identity, sums=[sum(row) for row in zip(*vectors.values())])
        for mode in ("reverse","protect"):
            cert = json.loads((HERE/"proofs"/f"{option}-{mode}.json").read_bytes())
            require(cert["sha256"] == identity and cert["mode"] == mode, "Wrong proof")
            result[option][mode] = prove(vectors,mode,cert["certificate"])
    return result


if __name__ == "__main__":
    info = inspect(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
    print(json.dumps(info,sort_keys=True,indent=2))
