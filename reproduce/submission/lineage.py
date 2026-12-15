"""Match daily decisions with the independent D6 regression input tables.

All comparisons use keys, exact clocks and integer quarter-units. No feedback
source, weight or forecast is selected here. Run after the sealed studies.
"""
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from evidence import need, table, pick, LEADS


def index(rows, key):
    by = {key(r):r for r in rows}
    need(len(by)==len(rows), "Duplicate case")
    return by


def release(r):
    # This archive has one-second stamps in UTC.
    return datetime.strptime(r, "%Y-%m-%dT%H:%M:%SZ")


def align(row, item, src):
    h = int(row["lead"])
    decision = row["decision"]
    k = (h+3)//24
    tag = "lag"+str(k)
    x,f = int(row["x"]), int(row["f"])
    need(item["target_utc"]==src["target_utc"]==row["target"]+"T20:00:00Z"
         and item["lead"]==src["lead"]==row["lead"]
         and item["decision_utc"]==src["decision_utc"]==decision, "Different clocks")
    need(item["pair"]==row["pair"] and item["x"]==str(x) and int(item["step"])==f-x,
         "Inconsistent report values")
    need(src["current"]==row["source"], "Input identifier")
    paired = row["pair"]=="1"
    need(row["current"]==(row["source"] if paired else ""), "Current report")
    lag = paired and item[tag+"_absent"]=="0"
    need((src[tag] if lag else "")==row["lag"], "Lag identifier")
    at = max(src["current_at"], src[tag+"_at"] if lag else "")
    whole = max(v for key,v in src.items() if key.endswith("_at"))
    need(at==row["release"] and whole==item["latest_release"] and at<=whole<=decision,
         "Source availability")
    if lag:
        need(date.fromisoformat(row["lag"][:8])==release(decision).date()-timedelta(days=k),
             "Lag anchored to wrong day")
    change = -int(item[tag]) if lag else 0
    need(2*x+change==int(row["trend2"]),"Observed change")
    product = change*(f-x)
    need(int(row["state"])==(product>0)-(product<0), "Direction disagreement")


def verify(rules, numerical=None):
    key = lambda r:(r["target"], r["lead"])
    offered = index(table(rules/"issued/policy.csv"),key)
    losses = index(table(rules/"scores/losses4.csv"),key)
    annual = table(rules/"scores/mae.csv")
    initials = index(table(rules/"issued/initial.csv"), lambda r:(r["lead"],r["pool"]))
    need(len(initials)==9, "Initial weights")
    for r in initials.values():
        costs = list(map(int,r["loss4"].split()))
        need(len(costs)==5 and min(range(5),key=lambda i:(costs[i],abs(i-2),i))==int(r["q"]),
             "Initial fit")
        need(r["at"]<r["decision"] and r["last"]+"T20:00:00Z"<r["decision"],"Calibration clock")
    dates = [str(date(2024,1,1)+timedelta(days=i)) for i in range(1004)]
    need(set(offered)==set(losses)=={(d,h) for d in dates for h in LEADS},"Schedule")
    if numerical is not None:
        menu = numerical/"paired/run/replay/base/scores/menu"
        identify = lambda r:(r["target_utc"][:10],r["lead"])
        inputs = index(table(menu/"menu.csv"),identify)
        sources = index(table(menu/"sources.csv"),identify)
        need(len(inputs)==4107 and set(inputs)==set(sources) and set(offered)<set(inputs),
             "Training and test keys")
    matched=0
    paired=0
    checkmarks=0
    totals=Counter()
    series={}
    for (day,h), row in offered.items():
        t=release(row["decision"])
        need(t.hour==23 and t+timedelta(hours=int(h))==release(day+"T20:00:00Z")
             and row["release"]<=row["decision"], "Deadline")
        for name in ("C","D"):
            need(row[name+"_at"]<row["decision"] and row[name+"_last"]+"T20:00:00Z"<row["decision"],
                 "Late training label")
        if numerical is not None:
            align(row,inputs[(day,h)],sources[(day,h)])
            matched+=1
        loss=losses[(day,h)]
        state=row["state"]
        x,f=int(row["x"]),int(row["f"])
        delta=f-x
        first=initials[(h,state)]
        need(first["decision"]<=row["decision"], "Freeze too late")
        need(int(row["fixed_quarters"])==2*(1+int(state))
             and first["q"]==row["frozen_quarters"], "Wrong policy map")
        series.setdefault(day,loss["flux"])
        need(series[day]==loss["flux"],"Different verifier by lead")
        if row["pair"]=="1":
            paired+=1
        else:
            need(row["pair"]=="0" and not delta and state=="0", "Backup")
        for name in ("C","D","fixed","frozen","x","half"):
            if name in ("x","half"):
                pred=4*x+(2 if name=="half" else 0)*delta
            else:
                q=int(row[name+"_quarters"])
                pred=int(row[name+"_value4"])
                need(0<=q<=4 and pred==4*x+q*delta, "Nonmatching blend")
            actual=abs(4*int(loss["flux"])-pred)
            need(int(loss[name])==actual, "Loss in quarter units")
            for year in ("all",day[:4]):
                totals[(h,year,name)]+=actual
            checkmarks+=1
    for h in LEADS:
        for year in ("all","2024","2025","2026"):
            r=pick(annual,lead=h,period=year)
            count=sum(year=="all" or d.startswith(year) for d in dates)
            need(int(r["n"])==count,"MAE support")
            for name in ("C","D","fixed","frozen","x","half"):
                need(abs(Decimal(totals[(h,year,name)])/(4*count)-Decimal(r[name]))<=Decimal("5e-10"),
                     "Rounded MAE")
    result={"decisions":len(offered),"losses":checkmarks,"matched_to_menu":matched,
            "pairs":paired,"days":len(series),"year_and_lead_means":72}
    need(paired==2949 and checkmarks==18072, "Calendar support")
    if numerical is not None:
        ex=("2024-01-02","21")
        r=inputs[ex]
        need((r["x"],r["step"],r["old1"],series[ex[0]])==("136","4","4","142"),"Worked example")
        b=table(numerical/"paired/run/revisions/breakdown.csv")
        repeated=pick(b,lead="21",period="all",group="repeated",contrast="P_number")
        need(repeated["n"]=="325" and Decimal(repeated["loss_sum"])==0,"Repeats")
        result["example"]={"target":ex[0],"lead":21,"observed":136,"verified":142,
                           "current":140,"previous":140,"repeated":325}
    return result
