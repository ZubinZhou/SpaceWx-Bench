"""Rebuild release evidence and check every matched forecast chain against its issue time."""

import argparse
from pathlib import Path

from common import VALID, need, np, write
from inputs import configs, key, view
from metrics import panel


def rows(bank):
    for family in VALID:
        for period, clock, held in configs(family):
            name = key(family, period, clock, held)
            d = panel(bank, name)
            source = view(family, period, clock, held)
            for k in ["ids", "files", "slots", "issue"]:
                need(np.array_equal(getattr(source, k), getattr(d, k)), name + " " + k)
            for j, (slot, printed, other) in enumerate(source.evidence):
                eligible = max(slot, printed)
                if clock not in ("header", "duplicate"):
                    eligible = max(other, eligible)
                first = min(d.issue[(d.ids == j).any(axis=1)])
                need(
                    eligible <= first and (not source.stop or other < source.stop),
                    "availability " + name,
                )
                yield dict(
                    panel=name,
                    index=j,
                    file=d.files[j],
                    scheduled_utc=slot,
                    printed_utc=printed,
                    evidence_type="WMO" if clock == "wmo" else "archive-modification",
                    evidence_utc=other,
                    eligible_utc=eligible,
                    first_link_utc=first,
                    retained_before_utc=source.stop or "",
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    write(a.output, rows(a.bank))
