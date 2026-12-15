"""Check one frozen edition of the manuscript, studies and delivery evidence."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARTICLE = "SpaceWx-Bench-Article.zip"
POLICY = "SpaceWx-Bench-Direction.zip"
SOURCE = "SpaceWx-Bench-KDD-2027-Overleaf.zip"
PDF = "SpaceWx-Bench-KDD-2027-preview.pdf"
INPUTS = {
    ARTICLE: "dbdbd61bb078fd168b47ad3ad26e0dde4341a5b68cf2a724460cb33b7cea6329",
    POLICY: "4d0ea7f4bb9de3e93be34f50fdf7525f4ce31c89c465b586b1f88892b408d876",
}
CORE_AUDIT = "f93b8e44c2e5e1fa461eddac2de4dfee19d835ce948a0f5f0379c3b00af0038e"
CORE_RESULTS = "7ab0cb5f655a6c0b330b5c33135b08b3567ad8824b9f2cfd4f637902fba91ebb"
POLICY_AUDIT = "4e874db7cd9d9980228371526b65697a791955b3604cb68e686549501b2f454f"
POLICY_RESULTS = "6ad2e70c7f0227f67c997947f2b63feb00be07a11765acb1c36d5b7817157d18"
EDITION = "2026-12-15"
PIN = "https://github.com/ZubinZhou/SpaceWx-Bench/blob/main/reproduce/submission/RELEASE-20261215.md"
ARCHIVE = "https://github.com/ZubinZhou/SpaceWx-Bench/tree/full-materials/companions/increment/joint/submission"
MAIN = "5b34235b11630dcb6beaab9a8c287be0f2edd483"
MATERIALS = "0e836d00ee1df7d15c437d80334746e1e075daba"
PUBLIC = "https://github.com/ZubinZhou/SpaceWx-Bench/"


def need(condition, detail):
    if not condition:
        raise ValueError(detail)


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def save(file, value):
    with file.open("xb") as handle:
        handle.write((json.dumps(value, indent=2, sort_keys=True)+"\n").encode())


def safe(key):
    bits=key.split("/")
    need(all(r and r not in (".","..") and "\\" not in r and ":" not in r
             and not r.endswith((" ",".")) for r in bits), "Path: "+key)
    return Path(*bits)


def check_inputs():
    manifest = load(HERE/"MANIFEST.json")
    need(manifest["edition"]==EDITION and manifest["input_code"]==MAIN
         and manifest["input_data"]==MATERIALS, "Different input edition")
    entries = manifest["files"]
    local = {"check.py","lineage.py","evidence.py","policy.py","plot_policy.py",
             "rebuild.py","README.md","LICENSE","layout.json","SOURCES.md",
             "docs/UPDATE-SOURCES.md","requirements.txt","refit.txt","calendars/summary.csv"}
    local.update("calendars/"+name+"-grid.csv" for name in ("wind-field","psp-to-solo","solo-to-psp"))
    need(set(entries)==local | set(INPUTS) | {SOURCE,PDF} and entries.items()>=INPUTS.items(),
         "Different members or sources")
    for k,s in entries.items():
        file = HERE/safe(k)
        need(file.is_file() and file.resolve().is_relative_to(HERE) and sha(file)==s, "Changed "+k)
    return sha(HERE/"MANIFEST.json")


def members(file, n):
    with ZipFile(file) as archive:
        keys = archive.namelist()
        need(n==len(keys)==len(set(k.casefold() for k in keys)), "Archive roster")
        for k in keys:
            safe(k)
        return {k:archive.read(k) for k in sorted(keys)}


def expand(key, into, count):
    need(sha(HERE/key)==INPUTS[key], "Archive changed")
    blobs=members(HERE/key,count)
    into.mkdir()
    for k,data in blobs.items():
        f=into/safe(k)
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open("xb") as out:
            out.write(data)


def call(script, out, numeric, *args):
    env={k:v for k,v in os.environ.items() if k.upper() not in {"PYTHONPATH","PYTHONHOME"}}
    for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[var]="1"
    cmd=[sys.executable,"-IB" if numeric else "-IBS",script,out,*args]
    subprocess.run(cmd,env=env,check=True)


def confirm_studies(out, mode):
    core,rules = out/"core",out/"rules"
    record = load(core/"complete.json")
    extension = load(rules/"verified.json")
    active = mode!="audit"
    need(record["status"]=="verified" and record["mode"]==mode and
         record["numerical_replay"] is active and record["paired_rows"]==836
         and record["joint_files"]==(30 if active else 6), "Core replay")
    need(sha(rules/"verified.json")== (POLICY_RESULTS if active else POLICY_AUDIT)
         and extension["decisions"]==3012 and len(extension["checks"])==27
         and extension["band_rows_recomputed"]==(1056 if active else 0), "Direction controls")
    products=extension["inputs"]
    need(len(products)==4,"Policy dependencies")
    used=0
    for key,d in products.items():
        path=safe(key)
        need(sha(out/"direction/data"/path)==d,"Original dependency "+key)
        if active or key=="joint/inputs.zip":
            need(sha(core/path)==d,"Replay dependency "+key)
            used+=1
    if active:
        reference=sha(core/"portable.json")
        need(reference==record["portable"]==CORE_RESULTS and
             len(load(core/"portable.json")["files"])==147 and
             record["prior_forecasts"]==(24096 if mode=="refit" else 6024),"Numerical replay")
    else:
        reference=sha(core/"complete.json")
        need(reference==CORE_AUDIT,"Audit identity")
    return {"core":reference, "direction":sha(rules/"verified.json"),
            "core_files_compared":147 if active else 0, "matching_dependencies":used,
            "bands_recomputed":extension["band_rows_recomputed"],
            "prior_forecasts":record.get("prior_forecasts",0), "direction_tests":len(extension["checks"])}


def structure(files):
    body=files["main.tex"].decode()
    text="\n".join(b.decode() for k,b in files.items() if k.endswith(".tex") and "/" not in k)
    need(body.startswith(r"\documentclass[sigconf,review]{acmart}") and
         r"\section*{Use of Generative AI}" in body and r"\begin{acks}" in body and
         b"Authors pending" in files["authors.tex"], "Review format and disclosure")
    for link in (PIN, ARCHIVE, PUBLIC+"tree/"+MAIN, PUBLIC+"tree/"+MATERIALS+"/companions"):
        need(link in body, "Version link")
    labels = re.findall(r"\\label\{([^}]+)\}",text)
    refs = set(re.findall(r"\\(?:eqref|ref)\{([^}]+)\}",text))
    need(len(labels)==len(set(labels)) and refs<=set(labels),"Reference labels")
    corpus = re.findall(r"\\bibitem\{([^}]+)\}",body)
    cited = {k for group in re.findall(r"\\cite\{([^}]+)\}", text) for k in group.split(",")}
    need(set(corpus)==cited and len(corpus)==len(cited)==62,"Bibliography")
    fragments={k for k in files if k.endswith(".tex") and k not in ("main.tex","authors.tex")}
    assets=[k for k in files if k.startswith("figures/")]
    need(len(fragments)==25 and all(body.count(r"\input{"+k+"}")==1 for k in fragments)
         and len(assets)==6 and all(body.count(k)==1 for k in assets), "Paper components")
    need(len(re.findall(r"\\begin\{figure\*?\}",text))==text.count(r"\Description{")==7
         and len(re.findall(r"\\begin\{table\*?\}",text))==25, "Tables and figures")
    return body


def check_paper(out,active):
    import evidence
    import policy
    import plot_policy
    old = members(out/"article"/SOURCE,35)
    files=members(HERE/SOURCE,37)
    stable=set(old)-{"main.tex","README.md","conditional-fusion.tex","value-view.tex",
                     "joint-action.tex","joint-policy.tex"}
    need(set(files)==set(old)|{"direction.tex","direction-years.tex"}, "Editorial revision roster")
    need(len(stable)==29 and all(files[k]==old[k] for k in stable),"Changed historical content")
    report=load(HERE/"layout.json")
    need(report["status"]=="passed" and report["zip"]==sha(HERE/SOURCE)
         and report["tex"]["pdf"]==sha(HERE/PDF) and report["files"]==len(files)
         and report["source"]==MAIN and report["data"]==MATERIALS, "Different layout evidence")
    for variant in ("tex","mock"):
        check=report[variant]
        need(check["positions"]["References"][0]<=8 and len(check["captions"])==32
             and check["zip"]==sha(HERE/SOURCE),"Layout status")
    # In audit mode only the bands are read from the direction archive.
    core=out/"core"
    study=core/"study" if active else out/"article/scores"
    direction=out/"direction/results"
    for key in ("mae.csv","decomposition.csv","initial.csv","bands.csv"):
        if key!="bands.csv" or active:
            path=out/"rules"/("issued" if key=="initial.csv" else "scores")/key
            need(sha(path)==sha(direction/key), "Policy record "+key)
    tables = policy.build(direction,study)
    tables.update(policy.label_legacy(old))
    tables["direction.tex"]=plot_policy.draw(direction/"bands.csv")
    need(set(tables)=={"conditional-fusion.tex","value-view.tex","joint-policy.tex",
                       "joint-action.tex","direction-years.tex","direction.tex"}, "Fragments")
    gen=out/"tables"
    gen.mkdir()
    same={}
    for k,v in tables.items():
        need(v.encode()==files[k],"Different TeX "+k)
        (gen/k).write_bytes(v.encode())
        same[k]=sha(gen/k)
    body=structure(files)
    notes=evidence.trace(body,core,direction,study,HERE/"calendars")
    need(notes["groups"]==21 and notes["passage_deletions_detected"]==88,"Statement checks")
    save(out/"evidence.json",notes)
    return {"pages":report["tex"]["pages"],"top_level_files":len(files),
            "unchanged":len(stable),"figures":7,"tables":25,"references":62,
            "fragments":same, "evidence":sha(out/"evidence.json"),
            "selected_groups":notes["groups"],"text_deletions":notes["passage_deletions_detected"],
            "pdf":sha(HERE/PDF),"source":sha(HERE/SOURCE)}


def run(out,mode):
    need(sys.version_info[:2]==(3,11) and sys.implementation.name=="cpython","Use CPython 3.11")
    need(sys.flags.isolated and sys.dont_write_bytecode,"Use -IBS (audit) or -IB (numerical)")
    active=mode!="audit"
    need(not active or not sys.flags.no_site,"Use -IB for numerical modes")
    manifest=check_inputs()
    sys.path.insert(0,str(HERE))
    import lineage
    out.mkdir(parents=True,exist_ok=False)
    expand(ARTICLE,out/"article",45)
    expand(POLICY,out/"direction",21)
    print("Checking the historical package...",flush=True)
    call(out/"article/check.py",out/"core",active,"--mode",mode)
    print("Checking decisions, feedback clocks and the extended family...",flush=True)
    opts=["--replay","--inputs",out/"core"] if active else []
    call(out/"direction/check.py",out/"rules",active,*opts)
    records=confirm_studies(out,mode)
    linked=lineage.verify(out/"rules",out/"core" if active else None)
    save(out/"lineage.json",linked)
    paper=check_paper(out,active)
    need(manifest==check_inputs(),"Package changed during the run")
    # Keep the machine-specific receipt separate from the comparable evidence.
    env=dict(platform=platform.system(),architecture=platform.machine(),
             python=platform.python_version(),mode=mode,core_receipt=sha(out/"core/complete.json"))
    save(out/"environment.json",env)
    save(out/"complete.json",dict(status="verified",edition=EDITION,mode=mode,
         manifest=manifest,studies=records,lineage=linked,paper=paper))
    print("Verified",mode,out/"complete.json")
    print("Receipt SHA-256",sha(out/"complete.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path,help="A new output path")
    parser.add_argument("--mode",choices=("audit","replay","refit"),default="audit")
    config=parser.parse_args()
    run(config.out.resolve(),config.mode)
