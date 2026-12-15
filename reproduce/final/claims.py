"""Trace the numerical and verbal claims added in this edition of the article."""
from collections import Counter
import csv
from decimal import Decimal as D
import json
from pathlib import Path
import re
from zipfile import ZipFile

NAMES = ("bands.csv expanded.csv joint.csv marginal.csv margins.csv outages.csv overlap.csv "
         "performance.csv policies.csv ranges.csv split.csv thresholds.csv independent.json "
         "shared_witness.json timing.json two_episodes.json").split()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def structure(files):
    main = files["main.tex"].decode()
    alltex = "\n".join(data.decode() for k,data in files.items() if k.endswith(".tex") and "/" not in k)
    check(main.startswith(r"\documentclass[sigconf,review]{acmart}"), "ACM format")
    check(r"\section*{Use of Generative AI}" in main and r"\begin{acks}" in main, "Disclosures")
    labels = re.findall(r"\\label\{([^}]+)\}",alltex)
    refs = set(re.findall(r"\\(?:eqref|ref)\{([^}]+)\}",alltex))
    check(len(set(labels)) == len(labels) and refs <= set(labels), "Undefined reference")
    bib = re.findall(r"\\bibitem\{([^}]+)\}",main)
    used = {k for group in re.findall(r"\\cite\{([^}]+)\}", alltex) for k in group.split(",")}
    check(set(bib) == used and len(used) == len(bib) == 62, "Reference list")
    figures = [k for k in files if k.startswith("figures/")]
    fragments = set(k for k in files if k.endswith(".tex") and k not in ("main.tex","authors.tex"))
    check(len(figures) == main.count(r"\Description{") == 6 and all(main.count(k) == 1 for k in figures),
          "Figures")
    check(len(fragments) == 23 and all(main.count(r"\input{"+k+"}") == 1 for k in fragments)
          and len(re.findall(r"\\begin\{table\*?\}",alltex)) == 24, "Tables")
    return main


def trace(folder, main, example, theory):
    def table(name):
        with (folder/(name+".csv")).open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))
    def obj(name):
        return json.loads((folder/(name+".json")).read_bytes())
    results = {}
    def claim(tag, data, *words):
        check(tag not in results and all(x in main for x in words), "Text "+tag)
        results[tag] = dict(data=data, anchors=list(words))

    joint = {x["scenario"]:x for x in table("joint")}
    a,b = "radio_3541_reverse_all10", "radio_3542_reverse_all10"
    check(len(joint)==32 and joint[a]["eligible"]=="9" and joint[a]["status"]=="impossible"
          and joint[b]["episodes"]=="1006" and joint[b]["eligible"]=="985"
          and joint[b]["leaves"]=="129" and 3541==3600-59,"Eligibility")
    claim("clock", [a,b], "1,006 decision dates only nine", "3,541 seconds",
          "3,542 seconds this becomes 985", "129 terminal cases")
    def costs(base, entries):
        return [[int(joint[base+key][v]) for v in ("max_separate","minimum")] for key in entries]
    actual = costs("radio_3542_reverse_",["all10","H","P","G","Q","f","half"])
    check(actual==[[209,230],[209,226],[182,190],[100,108],[84,88],[62,129],[123,164]]
          and actual==costs("radio_10800_reverse_",["all10","H","P","G","Q","f","half"])
          and costs("radio_3542_protect_",["all10"])==[[168,209]],"Reversal costs")
    v = [int(x["minimum"]) for x in table("marginal") if x["archive"]=="radio"
         and x["mode"]=="reverse" and x["cap_or_period"]=="3542" and x["comparison"][0] in "HPGQ"]
    check(len(v)==10 and min(v)==74 and max(v)==209,"Individual costs")
    claim("reverse",actual,"74 to 209",r"\textbf{230}","209 on-time",
          "needs 62 files","together needs 129","unchanged at three hours")
    datecost = obj("two_episodes")
    check(next(x for x in table("outages") if x["group"]=="all10")["days"]==""
          and obj("independent")["timing"]["windows"]==1006*1007//2==506521
          and (datecost["files"],datecost["days"])==(872,892)
          and datecost["intervals"]==[["2024-01-05","2025-04-27"],["2025-08-10","2026-09-26"]],
          "Interruptions")
    claim("continuous",datecost["intervals"],"506,521 possible intervals","892 calendar days",
          "872 reports from 5 January 2024 through 27 April 2025","10 August 2025 through 26 September 2026")
    mean = min(D(x["witness_gap"]) for x in table("margins") if x["scenario"]==b)
    thresholds = {x["setting"]:int(x["minimum"]) for x in table("thresholds")}
    check(f"{mean:.5f}"=="0.00043" and thresholds==dict(exceed_5=245,exceed_10=263,
          every_field=231,relaxed_fields=229),"Extra certificates")
    w = obj("shared_witness")
    swap, = w["single_substitutions"]
    check(w["files"]==229 and swap["target"]=="2024-12-09" and (swap["original"],swap["alternative"])==(173,172)
          and min(swap["sums"])>0 and sum(x<0 for x in w["default_sums"])==1
          and round(w["default_sums"][1]/1e10,3)==-1.308 and round(swap["sums"][1]/1e10,3)==.692,"One field")
    claim("thresholds",thresholds,"0.00043","245 and 263","9 December 2024",
          "173 to 172",r"\textbf{229}",r"\textbf{231}","-1.308","+0.692")
    xs = costs("",[s+"_"+p+"_reverse_pair" for s in ("iem","ncei") for p in ("2023-25","2026")])
    check(xs==[[3,4],[6,7],[3,6],[6,7]],"Different losses")
    case, other = example["bulletins"]
    check(case["target"]=="2024-05-15" and case["delay"]==542 and case["printed"].endswith("12:25:00Z")
          and case["gap_thirds_percent2"]==[3,-925] and other["gap_thirds_percent2"]==[0,0],"Rerouting")
    claim("transfer",xs,"four at IEM and six at NCEI","from six to seven","542 seconds","0.125","0.0925")
    for name,n in (("bands",45),("expanded",81)):
        cc = table(name)
        check(len(cc)==4*n and len(set(x["contrast"] for x in cc))==n
              and all(x["n"]=="1004" and x["draws"]=="10000" and x["family"]==str(n) for x in cc)
              and len({(x["contrast"],x["clock"],x["width"]) for x in cc})==4*n,name)
        def span(term):
            group = [r for r in cc if r["contrast"]==term]
            check(len(group)==4 and len({x["estimate"] for x in group})==1, term)
            return tuple(round(z,3) for z in (D(group[0]["estimate"]),min(D(r["low"]) for r in group),
                          max(D(r["high"]) for r in group)))
        check(span("45_D-C")[2]<0 and span("45_D-half")[2]<0, "Primary policy signs")
    # Here cc is the larger family. All controls are retained.
    diffs = [span(str(h)+"_D-C") for h in (21,45,69)]
    check([x[0] for x in diffs]==list(map(D,("-.205","-.517","-.313")))
          and diffs[0][2]>0 and diffs[2][2]>0 and
          diffs[1][1:]==(D("-.866"), D("-.168")), "Expanded differences")
    changes = {x["period"]:round(D(x["change"]),3) for x in table("policies") if x["contrast"]=="45_D-C"}
    check([changes[str(t)] for t in range(2024,2027)]==list(map(D,("-.626","-.582","-.285"))),
          "Annual slices")
    claim("split",[[str(z) for z in row] for row in diffs],"0.517","0.626, 0.582 and 0.285",
          "[-0.866,-0.168]","45 to 81")
    for term in ("D-F","D-X","Dr-Cr"):
        check(span("45_"+term)[2]<0,term)
    for term in ("D-U","D-trend","D-G_plus","Bmr-Amr"):
        lo,hi=span("45_"+term)[1:]
        check(lo<0<hi,term+" unknown")
    check(span("45_D-U")[0]==D("-.014") and span("45_Dr-Cr")[0]==D("-.504")
          and span("21_B-Bm")[0]==D("-.166") and span("21_B-Bm")[2]<0,"Controls")
    parts = [x for x in table("split") if x["lead"]=="45" and x["period"]=="all"]
    check({x["state"]:(int(x["n"]),round(D(x["contribution"]),3)) for x in parts}
          =={"1":(468,D("-.299")),"-1":(402,D("-.218")),"0":(134,0)}, "Components")
    claim("alternatives",parts,"0.504","-0.014","0.166","468 days","402 with disagreement",
          "-0.299", "-0.218","no clear advantage")
    edition=example["editions"]
    rr=table("ranges")
    check(len(rr)==24 and all(D(x["low"])<=D(x["dsd"])<=D(x["high"]) and D(x["low"])*D(x["high"])>0
          and x["targets"]=="1004" for x in rr),"Field ranges")
    check([(x["common"],x["disagreement"]) for x in table("overlap")]
          ==[("995","13"),("993","7"),("993","7"),("993","0")], "Overlap")
    check((edition["fields"],edition["days"],edition["common"],edition["distinct"])==(3904,993,985,984)
          and edition["agreement"]==dict(all=972,index_report=7,index_dsd=6),"Editions")
    claim("fields",edition,"13 of 995 common dates","24 separate sign checks","3,904 qualifying",
          "984 have distinct","all agree on 972","seven and with DSD against the report on six")
    proof=example["prior"]["reverse"]
    check(example["prior"]["sums"]==[471,-569,-2316] and proof["required"]==[472,570,2317]
          and proof["achieved"]==[473,575,2324] and proof["weights"]==[33,1,27] and
          proof["lower"]==78705 and proof["ceiling"]==78702 and proof["separate"]==[22,25,123]
          and [[example[k][mode]["minimum"] for mode in ("reverse","protect")]
               for k in ("prior","history")]==[[190,378],[164,457]], "Adapter")
    claim("example",proof,"(471,-569,-2316)","(472,570,2317)","(33,1,27)","78,705","78,702",
          "190 achieves","(473,575,2324)","22, 25 and 123","falls to 164","from 378 to 457")
    check(theory == dict(separations=11,subset_yes=948,subset_no=437,patterns=193424),"Finite examples")
    claim("complexity",theory,"193,424","11 gaps","948 feasible","437 infeasible",
          "1+2(A-B)","1-2(A-B)","NP-complete")
    checks = obj("independent")
    check(checks["ridge_predictions"]==24120 and checks["maximum_error"]<5.1e-11 and
          checks["expanded_bands"]==324 and checks["primary_bands"]==180,"Independent scores")
    test=obj("timing")
    check(len(test["negative"])==25 and test["causal"]["prefix_predictions"]==6432 and
          test["enumeration"]["instances"]==96,"Timing checks")
    claim("independence",test["causal"],"24,120","6,432","25 malformed","96 mixed-sign")
    return results


def mutation_tests(folder, main, ex, theory):
    failed = []
    for phrase in ("129 terminal cases",r"\textbf{230}","892 calendar days", "173 to 172",
                   "542 seconds","-0.866","-0.014","3,904 qualifying","78,702","193,424","24,120"):
        try:
            trace(folder, main.replace(phrase,"ERR"), ex, theory)
        except ValueError as err:
            check(str(err).startswith("Text "),"Unexpected failure")
            failed.append(phrase)
        else:
            raise ValueError("Missed mutation "+phrase)
    return failed
