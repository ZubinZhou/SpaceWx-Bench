"""Negative controls for the restricted Ridge projection used in replication."""
import argparse
from contextlib import contextmanager
import csv
import json
import math
import os
from pathlib import Path
from check_references import inputs,require,ROOT
from numeric_identity import match,check_vector


@contextmanager
def mode(strict):
    key = "SPACEWX_STRICT_BYTES"
    initial = os.environ.get(key)
    os.environ[key] = "1" if strict else "0"
    try:
        yield
    finally:
        if initial is None:
            del os.environ[key]
        else:
            os.environ[key] = initial


def modify(raw,updates):
    lines = raw.split(b"\n")
    head = lines[0].decode().split(",")
    row = lines[1].decode().split(",")
    for col,fn in updates.items():
        idx = head.index(col)
        row[idx] = fn(row[idx])
    lines[1] = ",".join(row).encode("ascii")
    return b"\n".join(lines)


def tests(run,refs):
    accepted = []
    rejected = []
    for rel,(name,digest) in inputs().items():
        if rel.endswith("summary.csv"):
            continue
        b = (refs/name).read_bytes()
        require(match(b,digest)=="exact","Bad reference")
        small = modify(b,{"prediction":lambda s:str(math.nextafter(float(s),math.inf))})
        with mode(False):
            require(match(small,digest)=="ridge_8dp","Rounding fixture crossed a boundary")
            accepted.append(name)
            for changes,case in [
                ({"prediction":lambda s:str(float(s)+.0001)},"large change"),
                ({"prediction":lambda _:"nan"},"not finite"),
                ({"prediction":lambda _:""},"missing"),
                ({"issue_utc":lambda s:s.replace("T"," ")},"wrong issue"),
                ({"target_utc":lambda s:s.replace("Z","")},"wrong target")]:
                require(not match(modify(b,changes),digest),case+" accepted")
                rejected.append([name,case])
        with mode(True):
            require(not match(small,digest) and match(b,digest)=="exact","Strict mode")
            rejected.append([name,"strict roundoff"])
    book = json.loads((ROOT/"benchmark/issue_grid/numerical-lock.json").read_bytes())
    def find(name):
        return next(k for k,v in book.items() if v["reference"]=="D1/"+name)
    path = run/"calendar/input-grid/d1/ledger.csv"
    raw = path.read_bytes()
    with mode(False):
        require(match(raw,find("ledger.csv")),"Replay mismatch")
        for field in ("truth_nt","complete","missing_cells","legacy_member","reason","latest_nt",
                      "persistence_nt","mean_nt","strict_nt","filled_nt","field_nt","strong_nt"):
            changed = modify(raw,{field:lambda _: "0.12345"})
            require(not match(changed,find("ledger.csv")),"Accepted modified "+field)
            rejected.append(["D1 ledger",field])
        # A one-ULP shift to an observation cannot use the Ridge exception.
        for field in ("truth_nt","persistence_nt","latest_nt"):
            corrupted = modify(raw,{field:lambda s:str(math.nextafter(float(s),math.inf))})
            require(not match(corrupted,find("ledger.csv")),"Observation rounded")
            rejected.append(["D1 ledger",field+" nextafter"])
        with path.open(encoding="utf8",newline="") as f:
            data = [float(r["strict_nt"]) for r in csv.DictReader(f) if int(r["legacy_member"])]
        key = find("original-batch")
        require(check_vector(data,"nonidentical",key)=="ridge_8dp","Test vector changed")
        for altered,name in [(data[:-1],"truncated"),([float("nan")]+data[1:],"nonfinite"),
                             ([data[0]+1e-4]+data[1:],"large change"),(data[::-1],"reordered")]:
            require(not check_vector(altered,"nonidentical",key),"Wrong vector accepted")
            rejected.append(["D1 vector",name])
        require(not match(raw,key) and not check_vector(data,"x",find("ledger.csv")),"Wrong role")
        rejected.extend([["D1 ledger","wrong role"],["D1 vector","wrong role"]])
    with mode(True):
        require(not check_vector(data,"nonidentical",key),"Strict vector")
        rejected.append(["D1 vector","strict roundoff"])
    return dict(status="passed",nextafter_accepted=accepted,invalid_count=len(rejected),rejected=rejected)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("run","references","out"):
        p.add_argument("--"+key,type=Path,required=True)
    args = p.parse_args()
    result = tests(args.run,args.references)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print("Validated four permitted ULP changes and",result["invalid_count"],"negative controls.")
