"""Check selected paper claims against release data and test changes to the prose.

This is an audit of specific sign, scale, calendar and scope statements. A
successful result does not validate every sentence or the choice of questions.
"""
from csv import DictReader
from datetime import datetime, timedelta
from decimal import Decimal as D
import json
from pathlib import Path
import re

LEADS = ("21","45","69")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def data(f):
    return json.loads(f.read_bytes())


def table(f):
    with f.open(encoding="utf8",newline="") as stream:
        reader = DictReader(stream)
        need(len(set(reader.fieldnames)) == len(reader.fieldnames), "Duplicate header")
        return list(reader)


def pick(tab, **keys):
    hits = [r for r in tab if all(r[k]==v for k,v in keys.items())]
    need(len(hits)==1, str(keys))
    return hits[0]


def fmt(x, nd=3):
    return f"{D(x):.{nd}f}"


def require_text(text, fragments):
    for fragment in fragments:
        need(fragment in text, "Missing passage: " + fragment)


class Audit:
    def __init__(self, manuscript):
        self.ms = manuscript
        self.rows = {}

    def confirm(self, topic, origin, facts, *fragments):
        need(topic not in self.rows and fragments, topic)
        require_text(self.ms, fragments)
        self.rows[topic] = {"read":origin,"values":facts,"text":fragments}

    def test_edits(self):
        changes = 0
        for row in self.rows.values():
            snippets = row["text"]
            for sample in snippets:
                other = self.ms.replace(sample, "[removed]")
                try:
                    require_text(other, snippets)
                except ValueError:
                    changes += 1
                else:
                    raise ValueError("Undetected edit")
        return changes


def calendars(a, src):
    counts = {}
    for name in ("wind-field","solo-to-psp","psp-to-solo"):
        rows = table(src/(name+"-grid.csv"))
        t = [datetime.fromisoformat(r["issue_utc"].replace("Z","+00:00")) for r in rows]
        need(t == sorted(set(t)), "Schedule order or repeated issue")
        h = 72 if name == "wind-field" else 24
        need(all(datetime.fromisoformat(r["target_utc"].replace("Z","+00:00"))-d == timedelta(hours=h)
                 and r["prediction"]=="" for r,d in zip(rows,t)), "Unfilled template")
        counts[name] = [len(t), str(t[0].date()), str(t[-1].date())]
        if h==72:
            need(all(v-u==timedelta(hours=48) for u,v in zip(t,t[1:])), "D1 spacing")
    need(counts["wind-field"] == [692,"2023-01-01","2026-10-14"], "D1 edition")
    need([counts[k][0] for k in ("solo-to-psp","psp-to-solo")]==[818,522], "D3 edition")
    need("692 due per lead, 2023--25" not in a.ms,"Superseded schedule label")
    a.confirm("D1 and D3 schedules","calendars/*-grid.csv",counts,
              "692 issues per lead, 2023--Oct 2026","through 14 October 2026",
              "818 PSP, 522 Orbiter at 24 h")
    grid = table(src/"summary.csv")
    first = pick(grid,dataset="D1",analysis="primary")
    second = pick(grid,dataset="D1",analysis="sensitivity")
    need(first["verified"]==second["verified"]=="671" and first["eligible"]=="692","D1 support")
    need(D(first["upper95"])<0 and D(second["lower95"])<0<D(second["upper95"]),"D1 intervals")
    a.confirm("D1 fallback","calendars/summary.csv", [first["policy_delta"], second["policy_delta"]],
              "by "+fmt(-D(first["policy_delta"]))+"~nT","to "+fmt(-D(second["policy_delta"]))+"~nT")
    p, s = [pick(grid,task=k+"-grid") for k in ("solo-to-psp","psp-to-solo")]
    need(p["verified"]=="349" and s["verified"]=="419" and p["weighting"]==s["weighting"]=="orbit"
         and D(p["upper95"])<0 and D(s["lower95"])<0<D(s["upper95"]),"D3 sampling")
    need(D(p["d3_full_mse_lower"])<0<D(p["d3_full_mse_upper"]) and
         D(s["d3_full_mse_upper"])<0 and s["unverified_with_different_predictions"]=="1","D3 bounds")
    a.confirm("D3 sampling and support","calendars/summary.csv",
              [[r["verified"],r["policy_delta"],r["d3_full_mse_lower"],r["d3_full_mse_upper"]]
               for r in (p,s)],"349 of 818","on "+p["unverified_with_different_predictions"]+
              " unverified targets", "by "+fmt(-D(p["policy_delta"]),2)+"~km/s", "permits either ranking")


def storm(a, src):
    tab = table(src/"results/storm/risks.csv")
    def risk(period="1975-2025",scope="all",task="occupancy"):
        return pick(tab, learner="tree",event=task,sample=scope,period=period)
    main, complete, gap, early = risk(), risk(scope="complete"), risk(scope="any_gap"), risk("1975-1996")
    yearly = [risk(str(y)) for y in range(1975,2026)]
    def total(rows):
        return sum(D(r["sum_D_minus_W"]) for r in rows)
    need(sum(int(r["n"]) for r in yearly)==int(main["n"])==147800 and
         int(complete["n"])+int(gap["n"])==147800, "D2 calendar")
    need(abs(total(yearly)-total([main])) < D("1e-7") and
         abs(total(yearly[:22])-total([early])) < D("1e-7"),"D2 annual sums")
    share = fmt(100*total(yearly[:22])/total(yearly),1)
    need(share=="96.7" and D(complete["diff_1000"])>0>D(gap["diff_1000"]),"D2 contributions")
    a.confirm("D2 signed share","core/paired/data/companions/increment/results/storm/risks.csv",
              [main["n"],complete["n"],gap["n"],share,early["sum_D_minus_W"],main["sum_D_minus_W"]],
              r"96.7\%", "1975--96 contribute", "85,905 complete histories",
              fmt(-D(gap["diff_1000"]))+" thousandths")
    intervals=table(src/"results/storm/intervals.csv")
    entry=pick(intervals, family="annual",contrast="all_tree_entry")
    need(entry["size"]=="24" and D(entry["joint_lo"])<0<D(entry["joint_hi"]),"Entry uncertainty")
    a.confirm("D2 entry uncertainty","core/paired/data/companions/increment/results/storm/intervals.csv",
              [entry[k] for k in ("estimate","joint_lo","joint_hi")],
              "$["+fmt(entry["joint_lo"])+",+"+fmt(entry["joint_hi"])+"]$",
              "$+"+fmt(entry["estimate"])+"$")
    masks=table(src/"results/storm/masks.csv")
    rows=[pick(masks,period="1997-2025",event="entry",donor=str(y)) for y in range(1975,1997)]
    mean=sum(D(r["diff_1000"]) for r in rows)/len(rows)
    need(sum(D(r["diff_1000"])<0 for r in rows)==17,"D2 imposed gaps")
    mix=pick(table(src/"results/storm/mix.csv"),change="era_four",event="occupancy",learner="tree")
    need(abs(D(mix["composition"])+D(mix["within"])-D(mix["change_1000"]))<D("1e-8"),"Composition")
    a.confirm("D2 sensitivity","core/paired/data/companions/increment/results/storm/{masks,mix}.csv",
              [fmt(mean),mix["composition"],mix["within"]],fmt(mean),"Seventeen patterns",
              "$+"+fmt(mix["composition"])+"$","$+"+fmt(mix["within"])+"$")
    pairs=table(src/"paired/scores.csv")
    z=pick(pairs,suite="D2",model="tree",scope="complete",outcome="occupancy",period="1975-2025")
    for name, prop in (("A_given_B","B"),("B_given_A","A")):
        need(abs(D(z["AB"])-D(z[prop])-D(z[name]))<D("1e-8"),"Second addition")
    bounds=[r for r in table(src/"paired/intervals.csv") if r["suite"]=="D2"
            and r["outcome"] in ("entry","occupancy") and r["contrast"] in ("A_given_B","B_given_A")]
    need(len(bounds)==36 and all(D(r["joint_hi"])<0 and r["size"]=="252" for r in bounds),
         "D2 second additions")
    a.confirm("D2 two-update test","core/paired/data/companions/increment/paired/{scores,intervals}.csv",
              [z["A"],z["B"],z["AB"],z["interaction"],len(bounds)],
              fmt(z["A"])+" with Dst",fmt(z["B"])+" with wind",fmt(z["AB"])+" with both",
              fmt(z["interaction"]),"all 36 second additions","252-contrast")
    all_runs=data(src/"retrain/recheck.json")
    main_runs=data(src/"retrain/through-2025/through-score.json")
    cols=[all_runs["comparisons"][name] for name in ("entry","occupancy","Kp","Dst")]
    need(all(r["data_equal"] and not r["changed"] for r in cols)
         and sum(r["cells"] for r in cols)==3328 and all_runs["fits"]==416
         and main_runs["targets"]==147800 and main_runs["fits"]==408, "D2 refit receipts")
    a.confirm("D2 archived refits","core/paired/data/companions/increment/retrain",
              [all_runs["fits"],main_runs["fits"],sum(r["cells"] for r in cols)],
              "3,328 annual loss sums", "416 tree ensembles", "Only the two focal tree updates were refit")

def flux(a,src,study):
    raw=table(src/"results/radio/comparisons.csv")
    alt=table(src/"results/stress/scores.csv")
    def panel(k):
        return pick(raw,contrast=k,period="all",sample="calendar")
    issued=panel("21_f-vs-x")
    hist=panel("21_H_plus-vs-H")
    need(issued["n"]==hist["n"]=="1004" and D(issued["mae"])>0>D(hist["mae"]) and
         D(hist["update_mae"])>D(issued["base_mae"]),"Adopt or add")
    nums=[fmt(u[k],2) for u,k in [(issued,"base_mae"),(issued,"update_mae"),
                                  (hist,"base_mae"),(hist,"update_mae")]]
    a.confirm("D6 adoption and fitting","core/paired/data/companions/increment/results/radio/comparisons.csv",
              nums,nums[0]+" solar flux units", "forecast gives "+nums[1],
              "from "+nums[2]+" to "+nums[3],fmt(-D(hist["mae"]))+"~sfu",
              fmt(D(hist["update_mae"])-D(issued["base_mae"]))+"." )
    bands=table(src/"results/stress/intervals.csv")+table(src/"results/timing/origin.csv")
    bands=[r for r in bands if r["size"]=="56"]
    need(len(bands)==224,"Missing alignment")
    comparisons={}
    margin=table(study/"marginal.csv")
    for model in "HPGQ":
        for h in LEADS:
            if h=="69" and model in "PQ":
                continue
            key=f"{h}_{model}_plus-vs-{model}"
            sub=[w for w in bands if w["contrast"]==key]
            need(len(sub)==4 and all(D(w["joint_hi"])<0 for w in sub),"Joint sign "+key)
            need({(w["unit"],w["width"]) for w in sub}==
                 {(u,b) for u in ("day","origin_day") for b in ("28","56")},"Band designs")
            tab,col=(raw,"mae") if model in "HP" else (alt,"diff")
            slices=[pick(tab,contrast=key,sample="calendar",period=y)
                    for y in ("2024","2025","2026","all")]
            need([r["n"] for r in slices]==["366","365","273","1004"] and
                 all(D(r[col])<0 for r in slices), "Annual sign "+key)
            reported=D(slices[-1][col])
            v=pick(margin,comparison=model+h,mode="reverse",cap_or_period="3542")
            need(abs(D(v["sum"])/D(v["divisor"])-reported)<D("1e-8"),"Delivery contrast")
            need(all(abs(D(w["estimate"])-reported)<D("1e-8") for w in sub),"Band estimate")
            comparisons[model+h]=[r[col] for r in slices]
    need(len(comparisons)==10,"Ten comparisons")
    a.confirm("D6 ten gains","core/paired/data/companions/increment/results/{radio,stress,timing} and study/marginal.csv",
              comparisons, "in every annual slice","both block lengths and both date alignments",
              "ten regression gains")
    others={}
    for h in LEADS:
        key=h+"_S_plus-vs-S"
        cells=[w for w in bands if w["contrast"]==key]
        need(len(cells)==4 and all(D(w["joint_lo"])<0<D(w["joint_hi"]) for w in cells),"Siblings")
        others[h]=fmt(panel(key)["mae"])
    a.confirm("D6 sibling fields","core/paired/data/companions/increment/results/{stress/intervals,timing/origin}.csv",
              others,",".join(others.values()), "all uncertain")
    revisions=table(src/"revisions/breakdown.csv")
    values=[]
    for h in LEADS[:2]:
        def item(g):
            return pick(revisions,contrast="P_number",lead=h,period="all",group=g)
        total, changed, repeated = item("all"), item("revised"), item("repeated")
        need(D(total["calendar"])==1004 and D(total["per_schedule"])<0 and
             D(repeated["loss_sum"])==0 and D(changed["loss_sum"])==D(total["loss_sum"]),"Substitution")
        values.append([changed["n"],repeated["n"],fmt(-D(total["per_schedule"]))])
    a.confirm("D6 numerical revision","core/paired/data/companions/increment/revisions/breakdown.csv",
              values,values[0][0]+" and "+values[1][0]+" days",
              values[0][2]+" and "+values[1][2]+"~sfu","count zero difference")


def policies(a,folder):
    annual=table(folder/"mae.csv")
    bins=table(folder/"decomposition.csv")
    bands=table(folder/"bands.csv")
    fit=table(folder/"initial.csv")
    checks=[(r["family"],r["clock"],r["width"],r["contrast"]) for r in bands]
    need(len(checks)==len(set(checks))==1056,"Band keys")
    for width in ("28","56"):
        for clock in ("decision","target"):
            check=set()
            for size in (81,90,93):
                rows=[r for r in bands if r["width"]==width and r["clock"]==clock and r["family"]==str(size)]
                names={r["contrast"] for r in rows}
                need(len(names)==size and check<names and sum(bool(r["low"]) for r in rows)==size-10,
                     "Nested policy families")
                check=names
    def report(lead,year="all"):
        return pick(annual,lead=lead,period=year)
    starts=[]
    for h,day in zip(LEADS,(31,30,29)):
        row=report(h)
        need(row["n"]=="1004" and row["pairs"]=="983","Full support")
        train=[pick(fit,lead=h,pool=k) for k in ("1","-1","0")]
        need(all(r["decision"]==f"2023-12-{day}T23:00:00Z" and r["at"]<r["decision"] for r in train),
             "First deadline")
        need([r["q"] for r in train]==["3" if h=="69" else "4","1","2"],"Weights")
        starts.append([r["n"] for r in train])
        need(sum(int(r["n"]) for r in bins if r["lead"]==h)==1004,"State counts")
        for term in ("D-C","fixed-C","fixed-half","fixed-D","frozen-D"):
            rows=[r for r in bands if r["family"]=="93" and r["contrast"]==h+"_"+term]
            p,q=term.split("-")
            need(len(rows)==4 and all(abs(D(row[p])-D(row[q])-D(r["estimate"]))<D("2e-9")
                                      for r in rows),"Daily and pooled versions")
            if q=="D" or h!="45":
                need(all(D(r["low"])<=0<=D(r["high"]) for r in rows),"Contains zero")
            else:
                need(all(D(r["high"])<0 for r in rows),"45 h direction advantage")
    a.confirm("D6 first weights","direction/results/initial.csv",starts,
              ", ".join([starts[0][2],starts[1][2]])+" and "+starts[2][2]+" eligible pairs",
              r"$1,1,3/4$",r"$1,1/4,1/2$","before each lead's first test forecast")
    lead=report("45")
    diffs=[D(lead[k])-D(lead["D"]) for k in ("fixed","frozen")]
    a.confirm("D6 93-contrast controls","direction/results/{mae,bands}.csv",
              [list(map(str,diffs)),len(bands)],"$"+fmt(diffs[0])+"$ and $+"+fmt(diffs[1])+"$",
              fmt(D(lead["C"])-D(lead["D"]))+"~sfu",fmt(D(lead["C"])-D(lead["fixed"]))+" over Global",
              fmt(D(lead["C"])-D(lead["fixed"]))+" solar flux units",
              "expanded 93 contrasts", "include zero at every lead", "post hoc", "equivalence",
              "1,056 interval records")
    years=[report("45",yr) for yr in ("2024","2025","2026")]
    mismatches=[int(q["n"])-int(q["fixed_matches_D"]) for q in years]
    cells=[pick(bins,lead="45",state=k) for k in ("1","-1","0")]
    need(mismatches==[114,0,1] and [r["different"] for r in cells]==["0","112","3"]
         and sum(mismatches)+int(lead["fixed_matches_D"])==1004,"Identical decisions")
    need(abs(sum(D(r["total_error_gap"]) for r in cells)/1004-diffs[0])<D("2e-9"),
         "Direction decomposition")
    last=report("69","2026")
    need(D(last["C"])<min(D(last["fixed"]),D(last["D"])),"Last period")
    a.confirm("D6 negative results","direction/results/{mae,decomposition}.csv", [mismatches,cells,last],
              "889 of 1,004 days","115 differences, 114","112 disagreement days",
              "higher MAE than Global at 69~h")

def delivery(a,pre,study):
    solved=table(study/"joint.csv")
    def cost(tag):
        return pick(solved,scenario=tag)
    old=cost("radio_3541_reverse_all10")
    new=cost("radio_3542_reverse_all10")
    need(old["eligible"]=="9" and old["status"]=="impossible" and
         new["eligible"]=="985" and new["episodes"]=="1006" and new["status"]=="exact" and
         cost("radio_10800_reverse_all10")["minimum"]==new["minimum"], "Joint problem")
    singles=[int(r["minimum"]) for r in table(study/"marginal.csv")
             if r["cap_or_period"]=="3542" and r["mode"]=="reverse" and r["comparison"][0] in "HPGQ"]
    need(len(singles)==10 and max(singles)==int(new["max_separate"])<int(new["minimum"]),"Joint cost")
    protect=cost("radio_3542_protect_all10")
    a.confirm("Joint and individual reversals","study/{joint,marginal}.csv",
              [old,new,protect,singles],
              "3,541 seconds","3,542 seconds","985 can",str(min(singles))+" to "+str(max(singles))+" reports",
              r"requires \textbf{"+new["minimum"]+"}",protect["minimum"]+" on-time deliveries",
              "unchanged at three hours","fixed annual fits")
    outage=pick(table(study/"outages.csv"),group="all10")
    two=data(study/"two_episodes.json")
    length=int(new["episodes"])
    need(not outage["days"] and len(two["intervals"])==2,"Outages")
    levels={r["setting"]:r["minimum"] for r in table(study/"thresholds.csv")}
    a.confirm("Calendar and effect size","study/{outages,thresholds}.csv and two_episodes.json",
              [outage,two["intervals"],levels],
              f"{length*(length+1)//2:,} intervals",str(two["days"])+" calendar days",
              "minimum to "+levels["exceed_10"], "0.10~sfu")
    witness=data(study/"shared_witness.json")["single_substitutions"][0]
    need(min(witness["sums"])>0, "Shared verifier")
    a.confirm("Verification edition","study/shared_witness.json and thresholds.csv",
              [witness["target"],witness["original"],witness["alternative"]],
              r"\textbf{"+levels["relaxed_fields"]+"}",r"\textbf{"+levels["every_field"]+"}",
              str(witness["original"])+" to "+str(witness["alternative"])+"~sfu","unrecorded versions")
    task=[[cost(k)["max_separate"],cost(k)["minimum"]] for k in
          (site+"_"+period+"_reverse_pair" for site in ("iem","ncei") for period in ("2023-25","2026"))]
    need(task==[["3","4"],["6","7"],["3","6"],["6","7"]],"Kp and proxy")
    samples=data(pre/"examples.json")
    one, other=samples["bulletins"]
    kp,flare=one["gap_thirds_percent2"]
    need(other["gap_thirds_percent2"]==[0,0] and one["delay"]==542,"Rerouting")
    a.confirm("Shared SWPC bulletin","study/joint.csv and core/examples.json",
              [task,one,other],"four at IEM and six at NCEI", "six to seven",
              str(one["delay"])+" seconds",fmt(D(kp)/24),"by "+fmt(-D(flare)/10000,4),
              "All eight pointwise intervals include zero")
    ex=samples["prior"]["reverse"]
    need(sum(x*y for x,y in zip(ex["required"],ex["weights"]))==ex["lower"]>ex["ceiling"]
         and all(x<=y for x,y in zip(ex["required"],ex["achieved"])),"Toy proof")
    a.confirm("Participant certificate","core/examples.json",ex,
              f"{ex['lower']:,}",f"{ex['ceiling']:,}","list of "+str(ex["minimum"]),
              str(samples["prior"]["protect"]["minimum"])+" to "+
              str(samples["history"]["protect"]["minimum"]))
    theory=data(pre/"theory.json")
    a.confirm("Scope of the theorem","core/theory.json",theory,
              f"{theory['patterns']:,}","binary-encoded rational","increasing precision",
              "replaying its later states")


def trace(body,base,policy,study,grids):
    a=Audit(body)
    src=base/"paired/data/companions/increment"
    calendars(a,grids)
    storm(a,src)
    flux(a,src,study)
    policies(a,policy)
    delivery(a,base,study)
    return {"groups":len(a.rows),"passage_deletions_detected":a.test_edits(),"evidence":a.rows}
