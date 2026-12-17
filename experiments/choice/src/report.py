"""Build the decision tables and a small menu of reproducible example lists."""

import argparse
from pathlib import Path

from common import HERE, PRIMARY, VALID, load, need, np, read, save, sha, write
from metrics import alert_fields, outcomes, panel, runs, scores
from scan import expand


def alarm_rows(d, v, q, case):
    z = alert_fields(d, v, q)
    u = alert_fields(d, v, q, combined=True)
    for lead, h in enumerate([24, 48]):
        selected = d.lead == h
        y = d.y[selected]
        for i, k in enumerate(d.models):
            a = z.hit[lead, :, i]
            h0 = z.first[lead, :, i]
            flag = z.z[lead, :, i]
            yield dict(
                panel=d.name,
                case=case,
                model=k,
                lead=h,
                targets=len(y),
                brier=1000 * np.mean((v[selected, i] - y) ** 2),
                threshold=q[lead, i],
                positives=y.sum(),
                positive_alerts=np.sum(flag & (y == 1)),
                negative_alerts=z.false[lead, :, i].sum(),
                negatives=int((y == 0).sum()),
                false_rate=z.false[lead, :, i].sum() / (y == 0).sum(),
                events=z.n,
                timely=a.sum(),
                miss=(~a).sum(),
                late_only=((h0 > -10000) & ~a).sum(),
                no_match=(h0 == -10000).sum(),
                first_median_h=float(np.median(h0[a])) if a.any() else "",
                false_starts=z.alarms[lead, i],
                false_h=z.hours[lead, i],
                illustration=z.cost[lead, i],
                either_timely=u.hit[0, :, i].sum(),
                either_false=u.alarms[0, i],
                either_h=u.hours[0, i],
            )


def all_services(d, mask, q, tag):
    b, den, v = scores(d, mask)
    z = alert_fields(d, v, q)
    u = alert_fields(d, v, q, combined=True)
    cost = z.cost.sum(0)
    for j, m in enumerate(d.models):
        yield dict(
            panel=d.name,
            case=tag,
            removed=len(mask),
            model=m,
            brier=b[j] / den,
            rank=1 + (b < b[j]).sum(),
            behind=(b[j] - b.min()) / den,
            events=z.n,
            hit24=z.hit[0, :, j].sum(),
            hit48=z.hit[1, :, j].sum(),
            either=u.hit[0, :, j].sum(),
            miss=z.miss[:, j].sum(),
            false=z.alarms[:, j].sum(),
            hours=z.hours[:, j].sum(),
            cost=cost[j],
            excess=cost[j] - cost.min(),
            unique_false=u.alarms[0, j],
            unique_h=u.hours[0, j],
        )


def registered(d, frozen, front, raw, joint, dp):
    rows = [
        r
        for r in front
        if r["panel"] == d.name and r["clock_rule"] == "strict" and r["roster"] == "6"
    ]
    by = {(r["model"], r["score"]): r for r in rows}
    m = min(d.models, key=lambda k: float(by[k, "brier"]["nominal"]))
    a = min(d.models, key=lambda k: float(by[k, "cost3"]["nominal"]))
    result = {"nominal": []}
    pool = [
        r
        for r in raw
        if r["scope"] == "strict"
        and r["score"] == "brier"
        and int(r["wins"])
        and d.models[int(r["model"])] != m
    ]
    if pool:
        winner = min(pool, key=lambda r: (int(r["k"]), -int(r["margin"]), int(r["model"])))
        result["switch"] = expand(winner["margin_id"])
    result["probability"] = expand(by[m, "brier"]["regret_id"])
    result["alert"] = expand(by[m, "cost3"]["regret_id"])
    result["alarm_choice"] = expand(by[a, "cost3"]["regret_id"])
    result["disagreement"] = expand(
        next(
            r["worst_id"]
            for r in joint
            if r["panel"] == d.name and r["rule"] == "primary" and float(r["delta"]) == 0
        )
    )
    policy = frozen[d.name.split("-")[0]]["choice"]["nominal"]
    result["validation"] = expand(by[policy, "brier"]["regret_id"])
    if d.name in PRIMARY:
        for case, model in [("miss", m), ("deployment", policy)]:
            r = next(
                r
                for r in dp
                if r["panel"] == d.name
                and r["runs"] == "2"
                and r["method"] == model
                and r["score"] == "miss"
                and not r["rival"]
            )
            result[case] = list(map(int, r["indices"].split()))
    for label, mask in result.items():
        need(len(mask) <= d.cap and runs(d, set(mask)) <= 2, label)
    return result


def transfer(d, front, seal):
    data = seal[d.name.split("-")[0]]

    def group(key, metric):
        return {
            r["model"]: r
            for r in front
            if r["panel"] == key
            and r["clock_rule"] == "strict"
            and r["roster"] == "6"
            and r["score"] == metric
        }

    for metric, prefix in [("brier", ""), ("cost3", "alert_")]:
        earlier = group(data["validation"], metric)
        later = group(d.name, metric)
        for k in ["nominal", "worst", "regret"]:
            m = data["choice"][prefix + k]
            need(
                float(earlier[m][k]) == min(float(r[k]) for r in earlier.values()),
                "unexpected choice",
            )
            z = dict(
                panel=d.name,
                validation=data["validation"],
                metric=metric,
                criterion=k,
                choice=m,
                validation_value=earlier[m][k],
                hindsight="|".join(
                    j
                    for j in d.models
                    if float(later[j][k]) == min(float(v[k]) for v in later.values())
                ),
            )
            for key in ["nominal", "worst", "regret"]:
                z[key] = float(later[m][key])
                z[key + "_gap"] = z[key] - min(float(v[key]) for v in later.values())
            yield z


def supplements(d, seal, menu, events, dominance, archives):
    if d.name not in PRIMARY:
        return
    frozen = seal[d.name.split("-")[0]]["choice"]["nominal"]
    before = d.models[int(scores(d, [])[0].argmin())]
    for label, m, k in [
        ("retained", frozen, d.cap),
        ("pair", frozen, 2),
        ("unique", before, d.cap),
    ]:
        r = next(
            v
            for v in events
            if v["panel"] == d.name
            and v["rule"] == "primary"
            and v["model"] == m
            and v["goal"] == "missed"
            and int(v["cap"]) == min(k, d.cap)
        )
        menu[label] = list(map(int, r["indices"].split()))
    r = next(
        v
        for v in dominance
        if v["panel"] == d.name and v["rule"] == "combined" and v["winner"] == before
    )
    menu["unchanged"] = expand(r["old_miss_delta_id"])
    if d.name in archives:
        menu["archive"] = archives[d.name]


def main(args):
    frozen = load(args.valid / "seal.json")
    need(frozen["pins"] == sha(args.bank / "pins.json"), "seal")
    front = read(args.test / "front.csv") + read(args.valid / "front.csv")
    joint = read(args.trade / "trade.csv")
    dp = read(args.dp / "bounds.csv")
    alarms = []
    cases = []
    policies = []
    menu = {}
    event_rows = read(args.events / "event_limits.csv")
    dominance = read(args.pareto / "dominance.csv")
    archives = load(args.trace / "absent.json")
    args.out.mkdir(parents=True, exist_ok=False)
    for k in load(args.bank / "pins.json"):
        name = k[:-4]
        if name.startswith("legacy"):
            continue
        d = outcomes(panel(args.bank, name))
        q = np.array(frozen[name.split("-")[0]]["thresholds"]["5"])
        if name in VALID.values():
            alarms.extend(alarm_rows(d, d.p[:, 0], q, "nominal"))
            continue
        policies.extend(transfer(d, front, frozen))
        raw = read(args.test / "raw" / (name + "-6.csv"))
        menu[name] = registered(d, frozen, front, raw, joint, dp)
        supplements(d, frozen, menu[name], event_rows, dominance, archives)
        for label, mask in menu[name].items():
            cases.extend(all_services(d, mask, q, label))
            alarms.extend(alarm_rows(d, scores(d, mask)[-1], q, label))
    save(args.out / "lists.json", menu)
    for name, rows in [("alarms", alarms), ("replay", cases), ("transfer", policies)]:
        write(args.out / (name + ".csv"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("bank", "valid", "test", "trade", "dp", "out"):
        p.add_argument(k, type=Path)
    for key in ["events", "pareto", "trace"]:
        p.add_argument("--" + key, type=Path, default=HERE / "results")
    main(p.parse_args())
