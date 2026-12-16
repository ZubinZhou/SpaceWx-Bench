"""Regenerate the human-readable decision grid from the unrounded signs."""

from collections import defaultdict
from records_io import PANELS, SCOPES, RATES, leads, check


def display(rows):
    text = [
        "# Where does the decision change?",
        "",
        "[Back to the comparison](README.md) · [All signed scores](decisions.csv) · [Replay the same dates](consequences.csv)",
        "",
        "Each cell gives three signs in the order **T / P / S**. **+** means a strict improvement is guaranteed at this budget under the stated test. **−** means no such guarantee. T assumes next-day recovery. P assumes permanent loss. S estimates P by adding single-report effects and can be wrong.",
        "",
        "Bold marks any disagreement. For example, **+−−** shows a change under permanent loss. **++−** means both exact calculations support adoption but the approximation does not. The decision compares the fixed direction rule with repeating the reading. Rates are fractions of exposed reports, rounded down to whole reports.",
        "",
        "The crossing column gives the first report count at which the strict gain is lost, also ordered T / P / S. Each row has its own minimum. Pooling uses a single loss set across all leads.",
        "",
    ]
    labels = {
        "N96": "US 1996–2012",
        "B01": "Belgium 2001–12",
        "B13": "Belgium 2013–26",
        "N15": "US 2015–22",
        "N24": "US 2024–26",
    }
    data = defaultdict(list)
    for r in rows:
        data[r["scope"], r["panel"], str(r["lead_h"])].append(r)
    for scope in SCOPES:
        text.extend(
            [
                "## "
                + ("Complete triples" if scope == "triples" else "Full calendars"),
                "",
                "| Archive | Hours | Reports | Scored uses | Crossing | 0% | 1% | 5% | 10% | 25% | 100% |",
                "|---|---:|---:|---:|---|:---:|:---:|:---:|:---:|:---:|:---:|",
            ]
        )
        for panel in PANELS:
            for lead in leads(panel):
                group = data[scope, panel, str(lead)]
                check(tuple(int(g["percent"]) for g in group) == RATES, "rate order")
                r = group[0]
                crossing = " / ".join(str(r["first_nonpositive_" + k]) for k in "TPS")
                display = [
                    labels[panel],
                    str(lead),
                    f"{int(r['reports']):,}",
                    f"{int(r['verified_uses']):,}",
                    crossing,
                ]
                for g in group:
                    marks = "".join(
                        "+" if int(g["guarantee_" + k]) else "−" for k in "TPS"
                    )
                    display.append(
                        marks if len(set(marks)) == 1 else "**" + marks + "**"
                    )
                text.append("| " + " | ".join(display) + " |")
        text.append("")
    text += [
        "Both panels ending in 2026 stop in September. The early Belgian series starts in June 2001. The two calendars overlap. These are post-hoc historical checks. The cells are dependent and cannot estimate a probability of failure.",
        "",
        "SpaceWx-Bench, scientific use. [Source terms](RIGHTS.md) and [credits](CREDIT.txt). Solar sources include NOAA SWPC, NCEI, Penticton and SIDC, RWC Belgium, Royal Observatory of Belgium ([archive](https://www.sidc.be/spaceweatherservices/managed/services/applications/archive/), [catalogue](https://vo-tap.oma.be/tableinfo/sidc_f107_forecast.epn_core)). Preserve the [source notices](solar/SOURCES.md).",
        "",
    ]
    return "\n".join(text).encode("utf8")
