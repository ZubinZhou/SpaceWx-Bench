"""Build a self-contained, offline reading guide from the verified timing results."""
from base64 import b64encode
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from claims import need, rows


def label(key):
    if key.startswith("radio_"):
        _, cap, series = key.split("_")
        return {"all10":"All ten regressions", "f":"Forecast vs observation", "half":"Midpoint vs observation",
                "H":"History (H)", "P":"History and prior forecasts (P)", "G":"Offset (G)",
                "Q":"Offset and prior forecasts (Q)"}[series] + f" · {int(cap):,} s"
    archive, years = key.split("_")
    return archive.upper() + (" · 2023–25" if years == "2023-25" else " · Jan–Sep 2026") + " · 3 h"


def payload(folder, q):
    limits = {r["panel"]: r for r in rows(folder/"size/limits.csv") if r["unit"] == "relative"}
    grid = {k:dict(label=label(k), thresholds={}) for k in limits}
    for key, bound in limits.items():
        low, high = [Fraction(bound[k])*100 for k in ("lower_exact", "upper_exact")]
        need(0 <= high-low < Fraction(1,10), "Wide size interval")
        text = f"{float(low):.2f}%" if low==high else (
            f"{(low*1000//1)/1000:.3f} to {-((-high*1000)//1)/1000:.3f}%")
        grid[key].update(weak=f"{100*float(bound['weakest_separate']):.2f}%", shared=text)
    def number(s):
        return int(s) if s else None
    for row in rows(folder/"matched/comparison.csv"):
        key = row["panel"]
        rec = grid[key]
        rec.update(count=len(row["columns"].split()), dates=int(row["decisions"]),
                   exposed=int(row["exposed"]), cap=int(row["cap"]))
        k = str(int(2*Fraction(row["ratio"])))
        need(k not in rec["thresholds"], "Duplicate")
        rec["thresholds"][k] = dict(hard=number(row["all_lower"]), together=number(row["all_joint"]),
                                    run=number(row["range_days"]), uniform=bool(int(row["uniform_reversal"])))
    need(len(grid) == 25 and all(set(z["thresholds"]) == {"0","1","2"} for z in grid.values()), "Panels")
    return dict(grid=grid, toy=q["synthetic"], reader=q["reader"], simple=q["calendar"])


def render(folder, q):
    template = (Path(__file__).resolve().parent/"reader-template.txt").read_text(encoding="utf8")
    text = json.dumps(payload(folder, q), separators=(",",":"), ensure_ascii=True, sort_keys=True)
    need(template.count("@@VERIFIED@@") == template.count("@@HASH@@") == 1 and "<" not in text, "Template")
    template = template.replace("@@VERIFIED@@", text)
    script = template.split("<script>")[1].split("</script>")[0]
    checksum = b64encode(sha256(script.encode()).digest()).decode()
    return template.replace("@@HASH@@", checksum).encode()
