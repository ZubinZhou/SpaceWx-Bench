"""Perturb paper inputs in memory. No source or released file is changed.

First run verify_conditional.py on the same complete checkout.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import verify_conditional as v


def main(companions,output):
    tests=[
        ("coverage count",v.storm,"results/storm/risks",
         dict(period=v.PERIOD,sample="complete",event="occupancy"),"n","85904"),
        ("complete-case sign",v.storm,"results/storm/risks",
         dict(period=v.PERIOD,sample="complete",event="occupancy"),"diff_1000","-0.008"),
        ("early signed mass",v.storm,"results/storm/risks",
         dict(period=v.EARLY,sample="all",event="occupancy"),"sum_D_minus_W","0"),
        ("mask reversal count",v.storm,"results/storm/masks",
         dict(period=v.LATE,donor="average",event="entry"),"flipped","22"),
        ("coverage adjustment",v.storm,"results/storm/mix",
         dict(event="occupancy",change="era_four"),"composition","15.632"),
        ("second addend",v.second,"paired/scores",dict(suite="D2",outcome="occupancy",
         scope="complete",model="tree"),"A_given_B","0"),
        ("uncertain Kp gain",v.second,"paired/intervals",dict(suite="D2",outcome="Kp",scope="complete",
         model="tree",contrast="A_given_B"),"joint_hi","-0.001"),
        ("missing fallback dates",v.radio,"results/radio/support",dict(lead=21,period="all"),"scheduled","983"),
        ("nonexistent previous issue",v.radio,"results/radio/support",dict(lead=69,period="all"),"prior","1"),
        ("more training labels",v.radio,"results/stress/levels",dict(year=2024,lead=21),"train_n","365"),
        ("direct versus conditional",v.radio,"results/radio/identity",
         dict(period="all",contrast="21_H_plus-vs-H"),"increment","0.477"),
        ("retiming at threshold",v.delivery,"conditional/bounds",dict(contrast="all_H"),"first_strict","3541"),
        ("independent fields",v.delivery,"conditional/changes",dict(contrast="all_H",cap=3542),"upper","0.919"),
        ("calendar denominator",v.changes,"revisions/breakdown",
         dict(period="all",lead=21,group="all",contrast="P_number"),"calendar","982"),
        ("fake revision on repeat",v.changes,"revisions/breakdown",
         dict(period="all",lead=45,group="repeated",contrast="direct"),"loss_sum","1"),
        ("old value replaces new",v.changes,"revisions/bands",
         dict(lead=21,width=56,alignment="origin",contrast="Q_number"),"estimate","1.458"),
        ("overstated remainder",v.changes,"revisions/bands",
         dict(lead=21,width=28,alignment="target",contrast="P_rest"),"joint_lo","0.1"),
    ]
    # Confirm the same five routines succeed at baseline.
    for fn in (v.storm,v.second,v.radio,v.delivery,v.changes):
        fn(v.Rows(companions))
    failed=[]
    for tag,fn,source,filters,column,replacement in tests:
        class Altered(v.Rows):
            changed=False

            def row(self,name,**where):
                original=super().row(name,**where)
                if name==source and all(original[k]==str(x) for k,x in filters.items()):
                    if original[column]==replacement:
                        raise AssertionError("No effective alteration in "+tag)
                    self.changed=True
                    return dict(original,**{column:replacement})
                return original

        data=Altered(companions)
        try:
            fn(data)
        except ValueError:
            if not data.changed:
                raise
            failed.append(tag)
        else:
            raise AssertionError("Failed to reject "+tag)
    manifest=dict(rejected=failed,validator=v.sha(Path(v.__file__)),
                  negative=sha256(Path(__file__).read_bytes()).hexdigest())
    v.save(output,manifest)
    print("Rejected",len(failed),"altered statements or inputs")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("companions",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    main(a.companions,a.output)
