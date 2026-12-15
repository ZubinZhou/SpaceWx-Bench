"""Corruption tests on isolated copies of the released artifacts. No fits or score search."""
from pathlib import Path as P
import sys, hashlib, json, shutil
from zipfile import ZipFile
parent=P(__file__).resolve().parent
candidate=P(sys.argv[1]).resolve()
kit=P(sys.argv[2]).resolve()
out=P(sys.argv[3]).resolve()
if not __debug__ or hashlib.sha256(candidate.read_bytes()).hexdigest()!="82758238e08bc5256cd7b68f0220441fef096d10fe22f120f82f98e7027b4fb4":
    raise ValueError("Use this edition of the package and enable assertions")
out.mkdir()
sys.path.insert(0,str(parent.parent))
import check, lineage, evidence
from evidence import table
failures={}
def rejects(case,fn,hint):
    try:fn()
    except (ValueError,FileExistsError) as exc:
        assert hint in str(exc),str(exc)
        failures[case]=hint
        return
    raise RuntimeError("Accepted "+case)
dest=out/"copy"
with ZipFile(candidate)as z:
    for key in z.namelist():
        path=dest/check.safe(key)
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(z.read(key))
check.HERE=dest.resolve()
assert check.check_inputs()==check.sha(kit/"MANIFEST.json")
for fn in ["./file","C:/file","../escape","two//slashes","one\\two","a/."]:
    rejects("path "+str(len(failures)+1),lambda:check.safe(fn),"Path")
for key in [check.PDF,check.SOURCE,check.ARTICLE,check.POLICY,"calendars/summary.csv","layout.json","evidence.py"]:
    f=dest/key
    orig=f.read_bytes()
    f.write_bytes((kit/"rerun/article"/key).read_bytes() if key in (check.PDF,check.SOURCE) else orig[:-1])
    rejects("changed "+key,check.check_inputs,"Changed "+key)
    f.write_bytes(orig)
manifest=dest/"MANIFEST.json"
for key in ("input_code","input_data"):
    z=check.load(manifest)
    buf=manifest.read_bytes()
    z[key]="0"*40
    manifest.write_text(json.dumps(z),encoding="utf8")
    rejects("wrong "+key,check.check_inputs,"Different input edition")
    manifest.write_bytes(buf)
src=check.members(dest/check.SOURCE,37)
for before,after,msg in [(check.PIN,"obsolete","Version link"),(r"\label{fig:direction}",r"\label{fig:design}","Reference labels"),
                         (r"\cite{swift}",r"\cite{unknown}","Bibliography"),(r"\input{joint-action.tex}","","Paper components")]:
    k="direction.tex" if before==r"\label{fig:direction}" else "main.tex"
    assert before.encode() in src[k]
    stale=dict(src)
    stale[k]=src[k].replace(before.encode(),after.encode())
    rejects(msg,lambda:check.structure(stale),msg)
for k in ("replay","refit"):
    rejects("mode "+k,lambda:check.confirm_studies(kit/"out",k),"Core replay")
rules=kit/"rerun/rules"
menu=kit/"rerun/core/paired/run/replay/base/scores/menu"
p=next(k for k in table(rules/"issued/policy.csv") if k["target"]=="2024-01-02" and k["lead"]=="21")
def select(key):
    return next(r for r in table(menu/key) if r["target_utc"].startswith("2024-01-02") and r["lead"]=="21")
x=select("menu.csv")
s=select("sources.csv")
lineage.align(p,x,s)
for name,value,hint in [("current","wrong","Input identifier"),("lag1","wrong","Lag identifier"),
        ("decision_utc","2024-01-02T23:00:00Z","Different clocks"),
        ("lag1_at","2024-01-02T00:00:00Z","Source availability")]:
    rejects("source "+name,lambda:lineage.align(p,x,{**s,name:value}),hint)
for name,value,hint in [("x","142","Inconsistent report values"),("pair","0","Inconsistent report values"),
                         ("step","3","Inconsistent report values"),("lag1","99","Observed change")]:
    rejects("row "+name,lambda:lineage.align(p,{**x,name:value},s),hint)
for name,value,hint in [("state","1" if p["state"]!="1" else "-1","Direction disagreement"),("trend2","0","Observed change"),
                         ("release","2024-01-02T00:00:00Z","Source availability")]:
    assert p[name]!=value
    rejects("decision "+name,lambda:lineage.align({**p,name:value},x,s),hint)
calendar=out/"calendar"
shutil.copytree(dest/"calendars",calendar)
f=calendar/"wind-field-grid.csv"
f.write_bytes(f.read_bytes().replace(b"2026-10-14",b"2026-10-16"))
rejects("alter issue date",lambda:evidence.calendars(evidence.Audit(src["main.tex"].decode()),calendar),"Unfilled template")
policy=out/"policy"
shutil.copytree(kit/"rerun/direction/results",policy)
f=policy/"bands.csv"
body=f.read_text("utf8").splitlines()
f.write_bytes(("\n".join(body[:-1])+"\n").encode())
rejects("truncated intervals",lambda:evidence.policies(evidence.Audit(src["main.tex"].decode()),policy),"Band keys")
assert check.check_inputs()==check.sha(kit/"MANIFEST.json")
receipt=dict(status="passed",tested=len(failures),cases=failures,package=check.sha(candidate))
check.save(out/"faults.json",receipt)
print(len(failures),check.sha(out/"faults.json"))
