"""Audit the article and optionally compute the historical comparisons again."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BUNDLE = "SpaceWx-Bench-"
OLD = BUNDLE + "Evidence.zip"
JOINT = BUNDLE + "Joint.zip"
TEX = BUNDLE + "KDD-2027-Overleaf.zip"
PDF = BUNDLE + "KDD-2027-preview.pdf"
LOCKS = {
    OLD: "18b3c7515f4e5cbcb42d3d60c0be7ca1effa12babcf5873765e763588afb6bc1",
    JOINT: "8cc07fba983b7f25128b04cccd654b89e8ad2542ca8ed6ac53b0adecef059ab8",
    "bridge.md": "77e86580ac53dd23bac28c58382587c25395f371f89d015a72be1ce27adf881d",
}


def check(ok, name):
    if not ok:
        raise ValueError(name)


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def save(file, value):
    with file.open("x", encoding="utf8", newline="\n") as fh:
        json.dump(value, fh, allow_nan=False, sort_keys=True, indent=2)
        fh.write("\n")


def clean(name):
    p = Path(name)
    check(p.as_posix()==name and not p.is_absolute() and p.parts and ".." not in p.parts
          and ":" not in name and "\\" not in name,"Archive path")
    return p


def unpack(name, dest, count):
    # Only the two immutable releases specified above may be expanded.
    check(name in (OLD, JOINT) and sha(HERE/name)==LOCKS[name], "Dependency changed")
    with ZipFile(HERE/name) as z:
        check(len(z.namelist()) == len(set(z.namelist())) == count, "Archive roster")
        for item in z.namelist():
            target = dest/clean(item)
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("xb") as f:
                f.write(z.read(item))


def call(path, *args, extra=False, output=False):
    env = {k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONHOME","PYTHONPATH")}
    for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[k] = "1"
    cmd = [sys.executable,"-IB" if extra else "-IBS",path,*args]
    run = subprocess.run(cmd,cwd=path.parent,env=env,check=True,stdout=subprocess.PIPE if output else None)
    if output:
        return json.loads(run.stdout)


def manuscript(prior, control, summary, extra, th, out):
    import claims
    import tables
    paper = prior/"companions/increment/paper"
    legacy = paper/TEX
    layout = load(HERE/"layout.json")
    check(layout["status"]=="passed" and layout["tex"]["pdf"]==sha(HERE/PDF)
          and layout["zip"]==layout["tex"]["zip"]==sha(HERE/TEX),"Layout identity")
    for setup in ("tex","mock"):
        info = layout[setup]
        check(info["positions"]["References"][0]<=8 and len(info["captions"])==30,"Page limit")
    with ZipFile(HERE/TEX) as z:
        files = {v:z.read(v) for v in z.namelist()}
        check(len(z.namelist())==len(files)==35,"Source roster")
    with ZipFile(legacy) as earlier:
        stable = set(earlier.namelist())-{"main.tex","README.md"}
        check(len(stable)==28 and stable==set(layout["unchanged"]),"Earlier assets")
        for k in stable:
            check(files[k] == earlier.read(k) and sha256(files[k]).hexdigest()==layout["unchanged"][k],k)
    generated = tables.build(control)
    check(len(generated)==4,"Generated tables")
    (out/"tables").mkdir()
    for name,text in generated.items():
        (out/"tables"/name).write_bytes(text.encode())
        check(files[name]==text.encode() and sha256(files[name]).hexdigest()==layout["joint_files"][name],
              "New table "+name)
    check(sha256(files["figures/joint.pdf"]).hexdigest()==layout["joint_files"]["joint.pdf"],
          "Report figure")
    body = claims.structure(files)
    notes = claims.trace(control,body,extra,th)
    save(out/"claims.json",notes)
    rejects = claims.mutation_tests(control,body,extra,th)
    save(out/"mutations.json",rejects)
    check(len(rejects)==11 and len(notes)==11,"Source sensitivity")
    summary.update(article=sha(HERE/PDF), overleaf=sha(HERE/TEX), immutable_members=len(stable),
                   inherited_fragments=19, new_fragments=len(generated), figures=6,
                   claim_groups=len(notes), text_mutations=len(rejects), pages=layout["tex"]["pages"])


def compare(trial, case, joint, option):
    import bridge
    info = bridge.make_case(trial,joint/"inputs.zip",case,True)
    check(not info["ties"],"Example tied unexpectedly")
    tested = {}
    for mode in ("reverse","protect"):
        tested[mode]=call(joint/"enter.py",case/"case.json",mode,"--verify",
                         HERE/"proofs"/f"{option}-{mode}.json",output=True)
    save(case/"verified.json",tested)
    return info


def stream(out, previous, joint, mode):
    import test_bridge
    previous_trial = previous/"trial"
    script = previous/"stream/stream.py"
    base = previous/"run/replay"
    trials = out/"models"
    if mode=="refit":
        previous_trial = trials/"prior"
        call(script, base, previous_trial, extra=True)
    trials.mkdir(exist_ok=True)
    standard = trials/"history"
    standalone = trials/"independent"
    call(script, base, standard, "--history-only",extra=True)
    call(script, base, standalone, "--history-only","--model", HERE/"midpoint.py",extra=True)
    check(load(standalone/"complete.json")["custom"] is True,"External model flag")
    check(load(standalone/"seal.json")["entries"]==load(standard/"seal.json")["entries"]
          and load(standalone/"complete.json")["scores"]==load(standard/"complete.json")["scores"],
          "External predictions or scores differ")
    cases = out/"cases"
    for folder, key, tag in ((previous_trial,"prior","prior"),(standard,"history","history"),
                             (standalone,"independent","history")):
        compare(folder,cases/key,joint,tag)
    bad = test_bridge.check(previous_trial)
    check(len(bad)==16,"Adapter rejection tests")
    save(cases/"negative.json",bad)
    return cases


def run(out, mode):
    check(sys.version_info[:2]==(3,11) and sys.implementation.name=="cpython","Use CPython 3.11")
    manifest = load(HERE/"MANIFEST.json")
    files = manifest["files"]
    check(files.items()>=LOCKS.items() and all(k in files for k in ("check.py",TEX,PDF)),"Inventory")
    for k,digest in files.items():
        check(sha(HERE/clean(k))==digest, "Changed "+k)
    sys.path.insert(0,str(HERE))
    import claims
    import examples
    import constructions
    import portable
    out.mkdir(parents=True)
    scratch = out/"scratch"
    scratch.mkdir()
    for k in ("TMPDIR","TMP","TEMP"):
        os.environ[k]=str(scratch)
    print("Checking the earlier paired studies and article evidence...",flush=True)
    prior = out/"prev"
    previous = out/"paired"
    joint = out/"joint"
    current = out/"study"
    unpack(OLD,prior,197)
    unpack(JOINT,joint,35)
    call(prior/"check.py",previous,"--mode",mode,extra=mode!="audit")
    record = load(previous/"complete.json")
    check(record["tables"]==19 and record["rows"]==836 and record["tested"]==152,"Earlier paper")
    active = mode!="audit"
    print("Reconstructing shared report decisions...",flush=True)
    call(joint/"replay.py",current,*(["--full"] if active else []),extra=active)
    expected = load(joint/"expected.json")
    check(load(current/"complete.json")["checked"] and
          all(sha(current/k)==d for k,d in expected["all" if active else "timing"].items()),
          "Timing and decision outputs")
    for name in claims.NAMES:
        check(sha(HERE/"scores"/name)==expected["all"][name],"Stored output "+name)
        if (current/name).is_file():
            check(sha(current/name)==sha(HERE/"scores"/name),"Regeneration "+name)
    if active:
        print("Checking the two information sets and an independent midpoint worker...",flush=True)
    cases = stream(out,previous,joint,mode) if active else None
    model = examples.inspect(joint/"inputs.zip",cases)
    for tag in ("prior","history"):
        for question in ("reverse","protect"):
            if active:
                cost = load(cases/tag/"verified.json")[question]
                extra = model[tag][question]
                check(extra["minimum"]==cost["minimum"] and extra["separate"]==list(cost["individual"].values()),
                      "Independent proof")
    tests = constructions.check()
    save(out/"examples.json",model)
    save(out/"theory.json",tests)
    summary = dict(mode=mode, manifest=sha(HERE/"MANIFEST.json"), checked_members=len(files),
                   paired=sha(previous/"complete.json"), paired_rows=record["rows"],
                   examples=sha(out/"examples.json"), theory=tests,
                   joint_files=len(expected["all" if active else "timing"]), numerical_replay=active)
    if active:
        summary.update(csv=record["csv"], prior_forecasts=record["forecasts"],
                       additional_model=sha(out/"models/independent/complete.json"),
                       entry_checks=sha(cases/"negative.json"))
    manuscript(prior, current if active else HERE/"scores",summary,model,tests,out)
    if active:
        ledger = portable.ledger(out,mode=="refit")
        save(out/"portable.json",ledger)
        expected_ledger=load(HERE/"portable-lock.json")
        diff=sorted(k for k in set(ledger["files"])|set(expected_ledger["files"])
                    if ledger["files"].get(k)!=expected_ledger["files"].get(k))
        check(ledger==expected_ledger, "Portable results differ at "+str(diff[:10]))
        summary.update(portable=sha(out/"portable.json"),portable_counts=ledger["counts"])
    summary.update(claims=sha(out/"claims.json"),status="verified")
    save(out/"complete.json",summary)
    print("Article verified",mode,out/"complete.json")


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out",type=Path,help="Fresh output path")
    cli.add_argument("--mode",choices=("audit","replay","refit"),default="audit")
    args=cli.parse_args()
    run(args.out.resolve(),args.mode)
