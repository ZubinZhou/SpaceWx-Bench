"""Apply fixed February 2025 coefficients to new rolling or held models without test labels."""

from pathlib import Path
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import sys
import json
import gzip

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from decimal import Context, Decimal, localcontext
from functools import lru_cache

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "epochs"))
from fit import digest, hour, stamp, require, K
from deadlines import match
from exceedance import ERAS, CUT, PROTOCOL, KP, bulletins

SPEC = "a4e179e04effb97059975b0cf09ae0be4cf445746a9a9c01c8f9dd4a4b345e79"
SEAL = "a045b08744dac3ba794ebbfbbcda86638abd83b06599b09c4699484b8602d2aa"
START = hour(2026)
END = hour(2026, 10, 1)
UPDATES = "39f8efc50f808a15aa1303e7b0464d10c881263a8ff8656b57b96ae62983e451"


def fixed(root):
    require(digest(HERE / "protocol.md") == SPEC, "Changed study")
    f = root / "forecasts/exceedance/seal.json"
    require(digest(f) == SEAL, "Changed calibration")
    old = json.loads(f.read_bytes())
    require(
        old["cutoff"] == CUT and old["protocol"] == PROTOCOL and len(old["parameters"]) == 9,
        "Calibration origin",
    )
    return old


def freeze(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def store_csv(file, frame):
    body = frame.to_csv(index=False, lineterminator="\n").encode("utf8")
    with file.open("xb") as f:
        with gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0, compresslevel=6) as z:
            z.write(body)
    return sha256(body).hexdigest()


def unpack(folder, name):
    info = json.loads((folder / (name + ".json")).read_bytes())
    require(info["protocol"] == SPEC and info["calibration"] == SEAL, "Model protocol")
    with gzip.open(folder / (name + ".csv.gz"), "rb") as f:
        body = f.read(32 * 1024**2)
    require(sha256(body).hexdigest() == info["uncompressed"], "Forecast content")
    return info, pd.read_csv(BytesIO(body), float_precision="round_trip", low_memory=False)


# Evaluate the fixed logistic maps using canonical arithmetic. The final
# probability is binary64. This avoids platform-dependent libm rounding.
@lru_cache(maxsize=20000)
def log_odds(p):
    value = Decimal.from_float(max(1e-6, min(1.0 - 1e-6, float(p))))
    return (value / (1 - value)).ln()


@lru_cache(maxsize=100000)
def mapped(intercept, slopes, values):
    z = Decimal.from_float(intercept)
    for c, x in zip(slopes, values, strict=True):
        z += Decimal.from_float(c) * x
    return float(1 / (1 + (-z).exp()))


def apply(k, clock, params, b, msg, decimal_check):
    # The exact schedule and as-of join are the same as in epochs/exceedance.py.
    chosen = match(b, msg, "header" if clock == "header" else "modified")
    v = chosen[
        ["fit_year", "lead", "issue_utc", "target_utc", "native", "inclusive", "linear", "climate"]
    ].copy()
    v["clock"] = clock
    v["source_utc"] = chosen.scheduled_utc.fillna("")
    v["printed_utc"] = chosen.issued_utc.fillna("")
    v["kp_thirds"] = chosen.kp_thirds.astype("Int64")
    v["structural"] = chosen.structural.astype(int)
    has = chosen.bulletin.notna().to_numpy()
    require(len(chosen) == 2184 - k // 3 and sum(has) == (v.source_utc != "").sum(), "Bad coverage")
    v["second_utc"] = ""
    if clock != "header":
        key = msg[["scheduled_utc", "target_utc", "modified_utc"]].set_index(
            ["scheduled_utc", "target_utc"], verify_integrity=True
        )
        times = (
            key.reindex(pd.MultiIndex.from_frame(chosen[["scheduled_utc", "target_utc"]]))
            .modified_utc.fillna("")
            .to_numpy()
        )
        require(
            np.array_equal(has, times != "")
            and (times[has] <= chosen.issue_utc.to_numpy()[has]).all(),
            "Later transmission",
        )
        v["second_utc"] = times
    v["zero"] = 0.0
    if decimal_check:
        with localcontext(Context(prec=36)):
            values = {
                "logit": [log_odds(x) for x in chosen.native],
                "mean_forecast": [Decimal.from_float(float(x)) for x in chosen.mean_forecast],
                "bulletin": [
                    Decimal.from_float(float(x)) if ok else None
                    for x, ok in zip(chosen.bulletin, has, strict=True)
                ],
            }
    else:
        chosen["logit"] = logit(np.clip(chosen.native, 1e-6, 1 - 1e-6))
    (record,) = [r for r in params if r["lead"] == k and r["clock"] == clock]
    for name in ("cal_native", "cal_mean", "matched", "bulletin_only", "joint"):
        paired = name in ("matched", "bulletin_only", "joint")
        use = has if paired else np.ones(len(b), bool)
        value = v["cal_native"].to_numpy(copy=True) if paired else np.empty(len(b))
        if use.any():
            spec = record["models"][name]
            terms = spec["inputs"]
            require(len(terms) == len(spec["coef"]), "Calibration form")
            if decimal_check:
                with localcontext(Context(prec=36)):
                    value[use] = [
                        mapped(
                            spec["intercept"],
                            tuple(spec["coef"]),
                            tuple(values[t][i] for t in terms),
                        )
                        for i in np.flatnonzero(use)
                    ]
            else:
                x = np.full(int(use.sum()), spec["intercept"], dtype=float)
                for term, coefficient in zip(terms, spec["coef"], strict=True):
                    x += coefficient * chosen[term].to_numpy()[use]
                value[use] = expit(x)
        require(np.isfinite(value).all() and (value >= 0).all() and (value <= 1).all(), name)
        v[name] = value
    v["binary"] = np.where(has, chosen.bulletin >= 5, v.cal_native)
    return v


def run(reference, base, out, decimal_check=False):
    old = fixed(reference)
    source = KP / "data-2026"
    require(digest(source / "updates.csv") == UPDATES, "Changed NCEI forecasts")
    evidence, df = unpack(base, "base")
    require(len(df) == 13008 and len(evidence["evidence"]) == 6, "Forecast count")
    ncei, iem = bulletins(source)
    rows = []
    for k in K:
        issue = [stamp(i) for i in range(START, END - k, 3)]
        target = [stamp(i) for i in range(START + k, END, 3)]
        for year in (2026, 2025):
            panel = df[(df.fit_year == year) & (df.lead == k)]
            require(
                panel.issue_utc.tolist() == issue and panel.target_utc.tolist() == target,
                "Input ordering",
            )
            for clock in ERAS:
                rows.append(
                    apply(
                        k,
                        clock,
                        old["parameters"],
                        panel,
                        iem if clock == "wmo" else ncei,
                        decimal_check,
                    )
                )
    out.mkdir(parents=True, exist_ok=False)
    f = pd.concat(rows, ignore_index=True)
    require(
        len(f) == 39024 and not f.duplicated(["fit_year", "lead", "clock", "issue_utc"]).any(),
        "Incomplete combined forecasts",
    )
    sig = store_csv(out / "forecast.csv.gz", f)
    freeze(
        out / "forecast.json",
        dict(
            protocol=SPEC,
            calibration=SEAL,
            base=evidence["uncompressed"],
            uncompressed=sig,
            rows=len(f),
            clocks=ERAS,
        ),
    )
    print("Sealed", len(f), "test forecasts", sig)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("reference", "base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument(
        "--decimal-check",
        action="store_true",
        help="Recompute fixed logistic maps with 36-digit intermediates",
    )
    a = p.parse_args()
    run(a.reference, a.base, a.out, a.decimal_check)
