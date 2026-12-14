"""Negative checks with recomputed sidecars. Only scratch copies are changed."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_revisions as review
from submitted import table


def reject(tag,fn):
    try:
        fn()
    except ValueError:
        print("rejected",tag)
        return
    raise AssertionError("Accepted "+tag)


def modify(path,mutation):
    rows=review.records(path)
    mutation(rows)
    with path.open("w",encoding="ascii",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(base,folder):
    view=base/"base/scores/views/2024-21"
    with TemporaryDirectory() as d:
        tmp=Path(d)
        # Exercise the participant input reader independently of its digest check.
        for tag,which,f in [
                ("future input","test",lambda a:a[0].update(latest_release=a[0]["target_utc"])),
                ("unreleased label","train",lambda a:a[0].update(label_release="2024-01-01T00:00:00Z")),
                ("test label","test",lambda a:[r.update(observed="100") for r in a]),
                ("duplicate","test",lambda a:a.append(a[0])),
                ("hidden field","test",lambda a:[r.update(step="1") for r in a])]:
            p=tmp/(which+".csv")
            rows=review.records(view/p.name)
            for r in rows:
                for k in list(r):
                    if k=="step" or k.startswith("other"):
                        del r[k]
            with p.open("w",newline="",encoding="ascii") as out:
                writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            task=dict(cutoff=review.obj(view/"fold.json")["cutoff"],arm="base",older=True)
            task[which]=review.digest(p)
            table(tmp,task,which=="train")
            modify(p,f)
            task[which]=review.digest(p)
            reject(tag,lambda:table(tmp,task,which=="train"))
        data,_=review.build(base)
        for tag,file,f in [
                ("unreported stratum","breakdown.csv",lambda a:a.pop()),
                ("wrong denominator","breakdown.csv",lambda a:a[0].update(calendar=983)),
                ("wrong joint band","bands.csv",lambda a:a[1].update(joint_hi=0)),
                ("unpaired date blocks","bands.csv",lambda a:a[0].update(alignment="origin"))]:
            p=tmp/file
            shutil.copyfile(folder/file,p)
            modify(p,f)
            reject(tag,lambda:review.check_cells(tmp,base,data) if file=="breakdown.csv" else
                   review.check_intervals(tmp,data))
    print("Rejected 9 altered inputs and outputs.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("analysis",type=Path)
    a=p.parse_args()
    main(a.root,a.analysis)
