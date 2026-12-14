"""Read the public CSVs, regenerate all external paper tables and check selected claims.

This is a provenance check on a draft, not a test of causal explanations.
Use a matching source checkout and companions/ tree. No network or model run.
"""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_refit
import check_complete_years
from radio_entry import changed_table
import update_tables
import value_tables
from conditional import elements
from paired import pair_tables

LOCK = "7f9f727e7d385a7e87e02c30508b95f37df48faadcfbdf23ab6bec8aa6b4a320"
PERIOD = "1975-2025"
EARLY = "1975-1996"
LATE = "1997-2025"
LEADS = (21,45,69)


def check(ok,label):
    if not ok:
        raise ValueError(label)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path,x):
    with path.open("x",encoding="ascii",newline="\n") as fp:
        fp.write(json.dumps(x,indent=2,allow_nan=False,sort_keys=True)+"\n")


class Rows:
    def __init__(self,full):
        self.folder = full/"increment"
        self.data = {}
        self.trace = {}
        self.checks = 0

    def row(self,name,**where):
        if name not in self.data:
            path = self.folder/(name+".csv")
            with path.open(encoding="ascii",newline="") as fp:
                self.data[name]=list(csv.DictReader(fp,strict=True))
            self.trace[name]=dict(sha256=sha(path),queries={})
        found = [(i,x) for i,x in enumerate(self.data[name],2)
                 if all(x[k]==str(v) for k,v in where.items())]
        check(len(found)==1,(name,where,len(found)))
        i,x=found[0]
        self.trace[name]["queries"][str(i)]=dict(query=where,source=x)
        return x

    def value(self,row,**fields):
        for k,expected in fields.items():
            display=str(expected)
            if "." in display:
                digits = len(display.split(".")[1])
                got = f"{float(row[k]):.{digits}f}"
            else:
                got = row[k]
            check(got==display,(k,display,got))
            self.checks+=1


def storm(rows):
    def d(p,s,event="occupancy"):
        return rows.row("results/storm/risks",period=p,learner="tree",sample=s,event=event)
    for tag,count,e,o in (("all",147800,"0.810","-7.161"),("complete",85905,"1.708","0.008"),
                          ("any_gap",61895,"-0.437","-17.111")):
        for task,value in (("entry",e),("occupancy",o)):
            rows.value(d(PERIOD,tag,task),n=count,diff_1000=value)
    for kind in ("occupancy","entry"):
        for tag in (PERIOD,EARLY,LATE):
            group = [d(tag,s,kind) for s in ("old_gap","new_gap","both_gap","complete")]
            overall = d(tag,"all",kind)
            check(sum(int(v["n"]) for v in group)==int(overall["n"]),"D2 partition")
            check(abs(sum(float(v["sum_D_minus_W"]) for v in group)-
                      float(overall["sum_D_minus_W"]))<1e-8,"D2 sum")
    early = float(d(EARLY,"all")["sum_D_minus_W"])
    late = float(d(LATE,"all")["sum_D_minus_W"])
    total = float(d(PERIOD,"all")["sum_D_minus_W"])
    check(abs(total-early-late)<1e-8 and format(100*early/total,".1f")=="96.7","Signed share")
    for p,share in ((EARLY,"85.2"),(LATE,"9.0")):
        check(format(100*int(d(p,"any_gap")["n"])/int(d(p,"all")["n"]),".1f")==share,p)
    rows.value(d(LATE,"any_gap","entry"),diff_1000="2.591")
    gaps = [y for y in range(1975,2026) if int(d(y,"complete")["n"])==0]
    check(gaps==list(range(1984,1989)),"Shared support")
    for match,a,b,raw,adjusted in (("year",85905,47399,"-17.441","-7.317"),
                                    ("year_outcome_recent",84097,41573,"-15.935","-10.339")):
        v = rows.row("results/storm/matched",period=PERIOD,learner="tree",event="occupancy",match=match)
        rows.value(v,used_complete=a,used_gap=b,raw=raw,adjusted=adjusted)
    for name,task,comp,within in (("era_binary","occupancy","8.969","6.663"),
                                  ("era_four","occupancy","7.778","7.854"),("era_four","entry","0.240","2.338")):
        v=rows.row("results/storm/mix",learner="tree",event=task,change=name)
        rows.value(v,composition=comp,within=within)
        if name=="era_four" and task=="occupancy":
            rows.value(v,change_1000="15.632",mix_first="15.247",mix_second="0.309")
        names = ["complete","any_gap"] if name=="era_binary" else ["complete","new_gap","old_gap","both_gap"]
        x = 0.
        for s in names:
            a,b = d(EARLY,s,task),d(LATE,s,task)
            x += (int(b["n"])/84040-int(a["n"])/63760)*(float(a["diff_1000"])+float(b["diff_1000"]))/2
        check(abs(x-float(v["composition"]))<1e-8,"Mix")
    for task,x,y,n in (("entry","1.922","-3.580",17),("occupancy","-0.418","-36.714",0)):
        v=rows.row("results/storm/masks",period=LATE,event=task,donor="average")
        rows.value(v,original=x,diff_1000=y,flipped=n,donors=22)
    for outcome,recent,count,mean in (("entry",0,4301,"136.919"),("occupied_no_entry",1,4366,"-75.497")):
        v = rows.row("results/storm/case_mix",period=PERIOD,sample="complete",recent_D=recent,
                     outcome=outcome,event="occupancy")
        rows.value(v,n=count,point_1000=mean)
    for recent,count in ((0,361),(1,11156)):
        rows.value(rows.row("results/storm/case_mix",period=PERIOD,sample="all",recent_D=recent,
                            outcome="occupied_no_entry",event="occupancy"),n=count)
    rows.value(rows.row("results/wind/severity",period=PERIOD,sample="gap_18_vectors_both",
                        event="occupancy"),n=17197,gap="-4.401")
    for model in ("tree","linear","attention"):
        r = rows.row("results/storm/intervals",family="annual",contrast="gap_minus_complete_"+model+"_occupancy")
        check(r["size"]=="24" and float(r["joint_hi"])<0,"Occupancy shift")
    rows.value(rows.row("results/storm/intervals",family="calendar",width=56,
                        contrast="gap_minus_complete_tree_difference"),
               estimate="-14.973",joint_lo="-18.373",joint_hi="-11.574")


def second(rows):
    def item(task,model,scope,which):
        return rows.row("paired/intervals",suite="D2",outcome=task,scope=scope,model=model,contrast=which)
    for task in ("entry","occupancy","Dst","Kp"):
        for model in ("tree","linear","attention"):
            for scope in ("all","complete","gap"):
                for code in ("A_given_B","B_given_A"):
                    r=item(task,model,scope,code)
                    exception=task=="Kp" and code=="A_given_B" and (scope=="complete" or
                                                (scope=="all" and model=="linear"))
                    check(r["size"]==r["eligible"]=="252" and float(r["joint_lo"])<0
                          and (float(r["joint_hi"])>=0)==exception,"Second addition")
    rows.value(item("Kp","tree","complete","A_given_B"),estimate="-0.0006",joint_lo="-0.0034",joint_hi="0.0022")
    rows.value(rows.row("paired/scores",suite="D2",outcome="occupancy",model="tree",scope="complete",
                        period=PERIOD),A="62.300",B="62.292",AB="56.513",A_given_B="-5.779",B_given_A="-5.787")
    choices=[]
    for h in (21,45):
        for model in ("H","G"):
            for unit in ("target","issue"):
                for w in (28,56):
                    def lookup(code):
                        return rows.row("paired/intervals",suite="D6",model=model,lead=h,width=w,unit=unit,
                                        contrast=code)
                    a,b,contrast,i,old=map(lookup,("A_given_B","B_given_A","choice","interaction","A0"))
                    check(a["size"]==a["eligible"]=="28" and float(a["joint_lo"])<0<float(a["joint_hi"])
                          and float(b["joint_hi"])<0<float(contrast["joint_lo"]),"D6 asymmetry")
                    check(abs(float(a["estimate"])-float(b["estimate"])-float(contrast["estimate"]))<2e-8,
                          "Reverse contrast")
                    check((float(old["joint_hi"])<0)==(model=="H"),"Earlier forecasts")
                    positive=model=="H" or (h==45 and unit=="target" and w==28)
                    check((float(i["joint_lo"])>0)==positive,"Interaction")
                    if model=="G" and positive:
                        rows.value(i,joint_lo="0.006")
                    choices.append(float(contrast["estimate"]))
    check((format(min(choices),".3f"),format(max(choices),".3f"))==("0.497","1.043"),"Direct test")
    for level in ("H","G"):
        z=rows.row("paired/scores",suite="D6",period="all",model=level,lead=69)
        check(z["A"]==z["O"] and z["B"]==z["AB"],"No prior")


def scheduled(h,a,b):
    return f"{h}_{a}-vs-{b}"


def radio(rows):
    years = (2024,2025,2026)
    for h,p,b,u,v in ((21,1003,982,1,2),(45,996,976,0,1),(69,0,0,0,0)):
        rows.value(rows.row("results/radio/support",period="all",lead=h),scheduled=1004,pair=983,
                   revised=13,prior=p,both=b,other1_absent=u,other2_absent=v)
        for y,count in zip(years,(273,634,995)):
            x = rows.row("results/stress/levels",lead=h,year=y)
            rows.value(x,train_n=count)
            if h==21 and y==2024:
                rows.value(x,train_mean="162.4",test_mean="190.6",H_x="-0.329")
    rows.value(rows.row("results/radio/identity",period="all",sample="calendar",contrast="21_H_plus-vs-H"),
               f_minus_x="0.477",new_minus_f="0.327",base_minus_x="2.029",increment="-1.225")
    for m in ("H","G","P","Q"):
        for h in (LEADS if m in ("H","G") else LEADS[:2]):
            tag = scheduled(h,m+"_plus",m)
            for y in years:
                initial=m in ("H","P")
                table = "radio/comparisons" if initial else "stress/scores"
                field = "mae" if initial else "diff"
                z=rows.row("results/"+table,contrast=tag,sample="calendar",period=y)
                check(float(z[field])<0,"Annual increment")
            for table,family in (("stress/intervals","combined"),("timing/origin","origin")):
                for w in (28,56):
                    z=rows.row("results/"+table,family=family,width=w,contrast=tag)
                    check(z["size"]==z["included"]=="56" and float(z["joint_hi"])<0,"Pooled increment")
    def family(h,a,b):
        return rows.row("results/stress/intervals",family="combined",width=56,contrast=scheduled(h,a,b))
    for h in LEADS:
        q=family(h,"S_plus","S")
        check(float(q["joint_lo"])<0<float(q["joint_hi"]),"Other horizons")
        for m in ("H","P") if h<69 else ("H",):
            check(float(family(h,m+"_innovation",m)["joint_hi"])<0<float(family(h,m+"_copy",m)["joint_lo"]),
                  "Ridge controls")
    for m in ("H","P"):
        check(float(family(21,m+"_plus","half")["joint_lo"])>0,"Simple midpoint")
    for m in ("f","H_plus"):
        x=family(21,m,"x")
        check(float(x["joint_lo"])<0<float(x["joint_hi"]),"Measured uncertainty")
    rows.value(family(69,"G_plus","x"),estimate="-1.998")
    rows.value(family(69,"G_plus","trend"),estimate="-1.400")
    rows.value(family(69,"G_plus","half"),estimate="-0.844",joint_lo="-1.940",joint_hi="0.251")
    for h,n,eq,raw,screen in ((21,979,963,"-0.097","-0.097"),(45,975,967,"-0.045","-0.045"),
                              (69,960,958,"-0.160","0.070")):
        def part(group):
            return rows.row("results/stress/route_parts",period="all",arm="direct",route="available",
                            lead=h,group=group)
        rows.value(part("equal"),n=eq)
        rows.value(part("different"),n=n-eq)
        rows.value(rows.row("results/timing/screen",period="all",lead=h),raw=raw,screened=screen)
        if h==69:
            rows.value(part("different"),sum_sfu="-219.000")
            rows.value(part("absent"),sum_sfu="58.000",n=23)
    for h,e in zip(LEADS,("0.235","-0.283","-1.153")):
        rows.value(rows.row("results/entrant/results/bands",contrast=scheduled(h,"plus","base"),width=56),estimate=e)


def delivery(rows):
    def bound(name):
        return rows.row("conditional/bounds",contrast=name)
    rows.value(bound("all_H"),n=3012,files_cap=220,first_strict=3542)
    rows.value(bound("all_f"),n=3012,files_cap=18)
    rows.value(bound("69_H_plus-vs-x"),files_cap=1,first_strict=1442,estimate="-0.0008")
    r = rows.row("conditional/changes",contrast="all_H",cap=3000)
    check(r["removable"]=="9" and float(r["upper"])<0,"50 minutes")
    rows.value(rows.row("conditional/changes",contrast="all_H",cap=3542),removable=985,
               upper="0.673",independent_upper="0.919",common="0.000")
    cases=[]
    for m in ("H","P","G","Q"):
        for h in (LEADS if m in ("H","G") else LEADS[:2]):
            name=scheduled(h,m+"_plus",m)
            v=bound(name)
            check(v["first_strict"]=="3542" and float(v["estimate"])<0
                  and not v["uniform_strict"],"Reversals")
            cases.append(int(v["files_cap"]))
    check(min(cases)==74 and max(cases)==209 and len(cases)==10,"Minimum reports")
    info=read(rows.folder/"conditional/arrival.json")
    audit=read(rows.folder/"conditional/audit.json")
    check(info["decisions"]==1006 and info["ambiguous_files"]==986 and info["slack"]+1==10142
          and info["historical"].startswith("20240618"),"Older issue")
    check(audit["examples"]==124 and audit["contrasts"]==62 and audit["numeric_checks"]==4960,
          "Delay calculation")


def changes(rows):
    expected={21:(982,325,657,"-0.814","-1.232","-0.456","-1.458","-3.402","-1.238"),
              45:(976,338,638,"-1.080","-1.179","-0.614","-1.444","-3.314","-1.296")}
    for h,spec in expected.items():
        common,same,changed,*estimates=spec
        labels=("P_total","P_number","Q_total","Q_number","direct","half")
        for period,size in (("all",1004),(2024,366),(2025,365),(2026,273)):
            def cell(group,contrast):
                return rows.row("revisions/breakdown",lead=h,period=period,group=group,contrast=contrast)
            for tag in labels+("P_rest","Q_rest"):
                all_days=cell("all",tag)
                both=cell("both",tag)
                cases=[cell(k,tag) for k in ("no_current","no_prior","repeated","revised")]
                check(sum(int(x["n"]) for x in cases)==size==int(all_days["n"]) and
                      all(int(x["calendar"])==size for x in [all_days,both,*cases]),"Calendar")
                for ref,source in ((all_days,cases),(both,cases[-2:])):
                    check(sum(int(x["n"]) for x in source)==int(ref["n"]) and
                          abs(sum(float(x["loss_sum"]) for x in source)-float(ref["loss_sum"]))<5e-8 and
                          abs(float(ref["loss_sum"])/size-float(ref["per_schedule"]))<1e-8,"Partition")
                if tag in ("P_number","Q_number","direct","half"):
                    check(all(float(x["loss_sum"])==0 for x in cases[:3]) and
                          float(all_days["loss_sum"])<0,"Numerical substitution")
                if period=="all" and tag=="direct":
                    for x,total in zip([both,*cases],[common,21,983-common,same,changed],strict=True):
                        rows.value(x,n=total)
                if period=="all" and tag in labels:
                    rows.value(all_days,per_schedule=estimates[labels.index(tag)])
                if h==45 and tag=="P_rest":
                    check((float(all_days["per_schedule"])<0)==(period==2024),"P remainder by year")
            for name in ("P","Q"):
                for subset in ("all","both","repeated","revised","no_current","no_prior"):
                    t,num,other=[float(cell(subset,name+"_"+k)["loss_sum"]) for k in ("total","number","rest")]
                    check(abs(num+other-t)<1e-8,"Loss identity")
        for width in (28,56):
            for clock in ("target","origin"):
                for contrast in labels+("P_rest","Q_rest"):
                    r=rows.row("revisions/bands",lead=h,contrast=contrast,alignment=clock,width=width)
                    check(abs(float(r["estimate"])-float(rows.row(
                        "revisions/breakdown",lead=h,period="all",group="all",contrast=contrast
                        )["per_schedule"]))<1e-8,"Schedule")
                    if contrast in labels:
                        check(float(r["joint_hi"])<0 and float(r["delete_max"])<0,"Family of 16")
                    elif contrast=="P_rest":
                        covers=float(r["joint_lo"])<=0<=float(r["joint_hi"])
                        check(covers==(h==45 or width==28),"Remainder instability")


def worked_example(ex):
    def table(path):
        with path.open("r",encoding="ascii",newline="") as fp:
            return list(csv.DictReader(fp,strict=True))
    cut="2024-01-01T23:00:00Z"
    folder=ex/"radio/data"
    eligible=[r for r in table(folder/"report.csv")
              if r["date"] in ("2023-12-31","2024-01-01") and r["release"]<=cut and r["status"]=="ready"]
    check(len(eligible)==2 and sorted({r["date"] for r in eligible})==["2023-12-31","2024-01-01"]
          and next(r["flux"] for r in eligible if r["date"]=="2024-01-01")=="136","Observation")
    predictions=[r["flux"] for r in table(folder/"values.csv")
                 if r["doc"] in {q["doc"] for q in eligible} and r["date"]=="2024-01-02"]
    check(predictions==["140","140"],"Repeated prediction")
    target,=[r for r in table(folder/"daily.csv") if r["date"]=="2024-01-02" and r["primary"]=="1"]
    check(target["flux"]=="142" and target["eligible_utc"]=="2024-04-07T20:25:59Z","Target")
    record,=[r for r in table(ex/"increment/data/radio/predictions.csv")
             if r["decision_utc"]==cut and r["lead"]=="21"]
    b,new=float(record["P"]),float(record["P_plus"])
    check(record["target_utc"]=="2024-01-02T20:00:00Z" and [f"{v:.3f}" for v in
          (b,new,abs(b-142)-abs(new-142))]==["144.117","143.546","0.571"],"Example")


def review_receipts(root):
    kit=root/"revisions"
    verify=kit/"verification"
    archive=sha(kit/"SpaceWx-Bench-Review.zip")
    check(archive=="1ff71f23affddd20c2c33da60fba3f5dbba5919f18bf471ae2f0f90679bff24f","Review archive")
    current=read(verify/"verified.json")
    seal=read(verify/"seal.json")
    check(sha(verify/"seal.json")==current["seal"] and len(seal["files"])==current["processes"]==72 and
          seal["entrant"]==current["model"]==sha(HERE/"radio_entry/submitted.py") and
          current["driver"]==sha(HERE/"radio_entry/roundtrip.py") and current["checked"]==24096 and
          current["outcomes"]["Q"]["scores"]==sha(verify/"model-scores.csv") and
          max(r["maximum"] for r in current["outcomes"].values())<5.10e-11,"Model entry")
    for name in ("windows","linux"):
        record=verify/(name+".json")
        status=read(record)
        restart=read(verify/("restart-"+name+".json"))
        check(sha(record)==restart["result"] and restart["rebuild"]==restart["zip"]==archive and
              status["paper"]==10 and status["csv"]==33 and status["refit"]==(name=="linux") and
              status["prior_receipt"]==sha(root/"paired/verification"/(name+".json")) and
              status["checked"]==restart["audit"]==sha(kit/"checked.json"),"Review restart")
        if name=="linux":
            check(status["trained_submission"]==sha(verify/"verified.json"),"Model check")
        for k,v in status["verified"].items():
            check(sha(kit/k)==v,k)
    v=read(kit/"checked.json")
    check((v["keys"],v["details"],v["bands"],v["totals"],v["sealed_comparisons"])==(2008,384,64,16,8032)
          and v["status"]==sha(kit/"status.json") and v["checker"]==sha(HERE/"radio_entry/check_revisions.py")
          and v["source"]==sha(HERE/"radio_entry/revisions.py"),"Independent revision check")
    return archive


def chronology(root):
    place=root/"stream"
    zip_id=sha(place/"SpaceWx-Bench-Stream.zip")
    check(zip_id=="6ce9a9ea511767417efa969c19d340c27f57724d544d057a55bb5d566c17196c","Chronology edition")
    linux=read(place/"linux.json")
    win=read(place/"windows.json")
    for restart in (linux,win):
        check(restart["driver"]==sha(HERE/"radio_stream/stream.py") and
              restart["test"]==sha(place/"test_seq.py") and restart["rebuild"]==restart["zip"]==zip_id and
              restart["checks"]["confirmed_issues"]==4 and
              len(set(restart["checks"]["rejections"]))==18,"Sequential interface")
        for tag in ("trial","history","entry"):
            q=restart["runs"][tag]
            check(q==linux["runs"][tag] and q["summary"]["forecasts"]==6024 and q["clock_checks"]==8214,
                  "Sequential trial "+tag)
            if tag!="entry":
                for key in ("scores","bands"):
                    check(q["summary"]["scores"]["entrant"][key]==sha(place/(tag+"-"+key+".csv")),
                          "Streamed score "+key)
    trained=read(place/"complete.json")
    ids=read(place/"seal.json")
    check(linux["runs"]["trained"]["complete"]==sha(place/"complete.json") and
          trained["processes"]==72 and trained["forecasts"]==24096 and
          trained["seal"]==sha(place/"seal.json") and ids["timestamp_checks"]==8214,"Trained stream")
    earlier=root/"revisions/verification"
    check({k+"/predictions/"+f:v for k,item in ids["entries"].items() for f,v in item["files"].items()}
          ==read(earlier/"seal.json")["files"],"All 72 forecast files")
    for k in ("G","H","P","Q"):
        for name in ("scores","bands"):
            check(trained["scores"][k][name]==read(earlier/"verified.json")["outcomes"][k][name],"Scored batches")
    return zip_id


def receipts(full):
    root=full/"increment"
    p=root/"verification"
    old=root/"conditional"
    second=root/"paired"
    old_records=read(p/"tables.json")
    check(len(old_records)==25 and sum(x["rows"] for x in old_records.values())==12529,"Counts")
    for name,row in old_records.items():
        check(sha(root/"results"/name)==row["sha256"],"Frozen result "+name)
    x=read(p/"equations.json")
    check(x["calendar"]==4107 and x["test"]==3012 and x["folds"]==9 and
          sum(v["forecasts"] for v in x["outputs"].values())==48192 and
          max(v["prediction_max"] for v in x["outputs"].values())<5.1e-11,"Prediction accuracy")
    check(len(read(p/"negatives.json")["rejected"])==19 and read(p/"raw.json")["checked_forecast_fields"]==8123,
          "Validation")
    v=read(p/"entrant.json")
    check((v["keys"],v["predictions"],v["summaries"])==(3012,6024,36) and v["author_run"],"Entrant")
    kit = sha(second/"SpaceWx-Bench-Paired.zip")
    check(kit=="0a01bc73b1c5bf3c48ebecde304c9b7db15dbc19ce7e92549fa2d51729cdd5e2","Paired kit")
    for name in ("linux","windows"):
        o=old/"verification"/(name+".json")
        q=second/"verification"/(name+".json")
        b=second/("verification/restart-"+name+".json")
        k=second/("verification/independent-"+name+".json")
        f=read(o)
        c=read(q)
        ref=read(b)
        chk=read(k)
        check(f["csv"]==25 and not f["strict"] and f["fits"]==c["refit"]==(name=="linux") and
              sha(o)==c["original"] and ref["result"]==sha(q) and ref["zip"]==ref["rebuild"]==kit,
              "Cross-platform verification")
        check(c["tables"]==31 and c["paper"]==9 and c["platform"].lower()==name and
              ref["audit"]==sha(k) and chk["comparisons"]==5124 and max(chk["max_abs"].values())<6.5e-9,
              "Auxiliary arm audit")
        for key,stamp in f["verified"].items():
            if key.startswith("delivery/"):
                check(sha(old/Path(key).name)==stamp,key)
        for key,stamp in c["verified"].items():
            check(sha(second/key)==stamp,key)
    check_refit.audit(full,HERE.parent/"experiments")
    check(read(root/"retrain/forecasts.json")["all"]["maximum"]<1.14e-13,"Refit point error")
    audit=read(root/"retrain/recheck.json")["comparisons"]
    check(all(audit[k]["data_equal"] and audit[k]["cells"]==832 for k in ("Dst","Kp","entry","occupancy"))
          and max(v["max_error"] for v in audit.values())<2.5e-14,"D2 loss sums")
    check_complete_years.audit(full,HERE.parent/"experiments")
    worked_example(HERE.parent/"experiments")
    return dict(zip=review_receipts(root),stream=chronology(root),paired_zip=kit,platforms=2,core_files=25,core_rows=12529,
                delivery_files=4,paired_files=2,revision_files=2,main_targets=147800)


def regenerate(full,paper,out):
    root = full/"increment"
    elements.generate(root/"results",root/"conditional",out/"changes",plots=False)
    pair_tables.make(root/"paired",out/"changes")
    changed_table.render(root/"revisions",out/"changes")
    check(sha(out/"changes/changed-rows.json")==sha(root/"revisions/changed-rows.json") and
          len(read(out/"changes/changed-rows.json")["bands.csv"]["rows"])==16,"Revision rows")
    value_tables.run(full,out/"value",plots=False)
    earlier = update_tables.render(full/"updates/outputs")
    old = ["update-"+k+".tex" for k in ("grid","contribution","bulletins","flares")]
    tables = {name:earlier[name][0] for name in old}
    for folder in ("changes","value"):
        for file in (out/folder).glob("*.tex"):
            tables[file.name]=file.read_bytes()
    check(len(tables)==19,"Expected 19 inputs")
    info = read(out/"changes/queries.json")
    q = read(out/"changes/paired-rows.json")
    check(sum(len(r["rows"]) for r in info.values())==247 and sum(len(r["rows"]) for r in q.values())==32,
          "Source links")
    check(sha(out/"changes/queries.json")==sha(root/"conditional/verification/queries.json")
          and sha(out/"changes/paired-rows.json")==sha(root/"paired/paired-rows.json"),"Row trace")
    with ZipFile(paper) as z:
        keys=z.namelist()
        check(len(keys)==len(set(keys))==30 and all(".." not in k and "\\" not in k and not k.startswith("/")
               for k in keys) and z.testzip() is None,"Paper inventory")
        main=z.read("main.tex").decode("utf8")
        for name,buf in tables.items():
            check(z.read(name)==buf and main.count("\\input{"+name+"}")==1,name)
        for key,expected in read(root/"conditional/verification/windows.json")["verified"].items():
            if key.startswith("paper/"):
                check(sha256(tables[Path(key).name]).hexdigest()==expected,key)
        refs=set(re.findall(r"\\bibitem\{([^}]+)\}",main))
        check(len(refs)==51 and refs=={k for group in re.findall(r"\\cite\{([^}]+)\}",main) for k in group.split(",")},
              "Citations")
        check(main.count(r"\Description{")==5 and main.count(r"\begin{table*}")==1 and
              set(re.findall(r"\\input\{([^}]+)\}",main))==set(tables)|{"authors.tex"},"Main file")
        fragments = [
            "147,800","85,905","61,895",r"96.7\%","5.779","5.787","17.478","252-comparison",
            "1,004","983","0.497","1.043","0.041","0.016","0.037","0.061","1.998",
            "1.400","0.844","-1.940,+0.251","0.235","1,006","10,142","3,542","74 and 209",
            "220","18 for replacing","5,124","48,192","12,529","1,199,680","325,584","124 feasible",
            "1.232","1.179","657","638","982","976","325 and 338","144.117","143.546","0.571",
            "72 prediction files","18 invalid","4,107 keys","384 rows","64 interval","24,096","72 processes","no new blind sample","We have no user receipt logs","simulated","exploratory"
        ]
        for token in fragments:
            check(token in main,"Missing context or claim "+token)
    check(sha(paper)==LOCK,"Wrong article revision")
    return {k:sha256(buf).hexdigest() for k,buf in sorted(tables.items())}


def audit(full,out,paper):
    out.mkdir(exist_ok=False,parents=True)
    rows=Rows(full)
    storm(rows)
    second(rows)
    radio(rows)
    delivery(rows)
    changes(rows)
    runs=receipts(full)
    tables=regenerate(full,paper,out)
    save(out/"rows.json",rows.trace)
    queries=sum(len(l["queries"]) for l in rows.trace.values())
    result=dict(source=sha(Path(__file__)),paper=sha(paper),checked_files=len(rows.trace),
                rows=queries,explicit_values=rows.checks,trace=sha(out/"rows.json"),
                generated=tables,receipts=runs)
    save(out/"passed.json",result)
    print("Verified",len(tables),"external table files,",queries,"rows and",rows.checks,
          "specified values plus contrast, timing and artifact checks.")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("companions",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--paper",type=Path)
    a=p.parse_args()
    audit(a.companions,a.out,a.paper or a.companions/"increment/paper/SpaceWx-Bench-KDD-2027-Overleaf.zip")
