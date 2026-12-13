"""Audit every unique archive identity consumed by verify_benchmark.

One receipt per source file. Horizons identities refer to the vector tables.
The extra inventory is a provider checksum listing, not a data series.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def load(name):
    return json.loads((ROOT/name).read_bytes())


def inventory(cache, extended=False):
    rows = {}
    def add(source,path,expected,kind="data"):
        name = path.name
        raw = path.read_bytes()
        if kind=="vectors":
            text = json.loads(raw)["result"]
            require(text.count("$$SOE")==text.count("$$EOE")==1,"Missing Horizons markers")
            raw = text.split("$$SOE")[1].split("$$EOE")[0].encode("ascii")
        token = sha256(raw).hexdigest()
        require(token==expected,"Archive identity changed: "+name)
        row = dict(source=source,kind=kind,file=name,identity_bytes=len(raw),sha256=token)
        require(rows.setdefault(name,row)==row,"Conflicting identities for "+name)
    frozen = load("benchmark/r2/reports/public_source_versions.json")["rows"]
    wind = cache/"wind"
    if (wind/"wind").is_dir():
        wind = wind/"wind"
    for k,r in frozen.items():
        if k.startswith("wind/"):
            add("Wind",wind/Path(k).name,r["expected_sha256"])
    require(len(rows)==219,"Original Wind sources")
    recorded = load("experiments/wind-history/lock.json")["inputs"]
    for i,r in enumerate(recorded):
        add("Wind",(cache/"wind-early" if i<65 else wind)/r["file"],r["sha256"])
    for y,r in load("experiments/dst-history/lock.json")["years"].items():
        name = "omni2_"+y+".dat"
        if int(y)>=2010:
            require(frozen["omni/"+name]["expected_sha256"]==r["sha256"],"Revised Dst source")
        folder = cache/"early" if int(y)<2010 else cache/"omni-source/omni"
        add("OMNI2",folder/name,r["sha256"])
    for k,r in load("experiments/time-transfer/lock.json")["inputs"].items():
        typ = "vectors" if "vector_sha256" in r else ("inventory" if k=="pvo_inventory" else "data")
        source = "JPL" if typ=="vectors" else ("PVO" if k.startswith("pvo") else "PSP and Solar Orbiter")
        expected = r["vector_sha256" if typ=="vectors" else "sha256"]
        add(source,cache/"transfer"/r["file"],expected,typ)
        if k in ("solo_orbits","psp_orbits") or "_annual_" in k:
            add(source,cache/"spacecraft"/r["file"],expected,typ)
    kinds = Counter(x["kind"] for x in rows.values())
    sources = Counter(x["source"] for x in rows.values())
    require(kinds==dict(data=345,inventory=1,vectors=3) and sources=={
        "JPL":3,"PVO":6,"Wind":284,"OMNI2":41,"PSP and Solar Orbiter":15},"Input counts")
    if extended:
        for y, info in load("experiments/dst-history/decision/lock.json")["years"].items():
            name = "omni2_"+y+".dat"
            add("OMNI2",cache/"decision"/name,info["sha256"])
        kinds = Counter(x["kind"] for x in rows.values())
        sources = Counter(x["source"] for x in rows.values())
        require(kinds == dict(data=367, inventory=1, vectors=3)
                and sources["OMNI2"] == 63 and len(rows) == 371, "Extended archive counts")
    return dict(status="passed",identities=len(rows),sources=dict(sources),kinds=dict(kinds),
                identity_bytes=sum(x["identity_bytes"] for x in rows.values()),
                rows=[rows[k] for k in sorted(rows)])


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--extended", action="store_true", help="Include 1963-84 OMNI2")
    args = p.parse_args()
    record = inventory(args.cache, args.extended)
    with args.out.open("x",encoding="utf8",newline="\n") as f:
        json.dump(record,f,sort_keys=True,indent=2)
        f.write("\n")
    print({k:v for k,v in record.items() if k!="rows"})
