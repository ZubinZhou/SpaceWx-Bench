"""Build the portable offline ZIP from the source tree and public results.

All inputs are named explicitly or selected by category from a fixed hash inventory.
ZIP entry times, permissions, compression and order are fixed for reproducibility.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from get_updates import inventory, in_bulletin_package

CORE = """
LICENSE CITATION.cff
docs/UPDATES.md docs/UPDATE-SOURCES.md
benchmark/archive_bounds.py benchmark/update-tasks.json benchmark/update-results.json
benchmark/origins/dst-grid.csv benchmark/origins/wind-field-grid.csv
benchmark/origins/psp-to-solo-grid.csv benchmark/origins/solo-to-psp-grid.csv
experiments/revision/orbits.csv experiments/revision/protocol.md experiments/epochs/protocol.md experiments/epochs/blend.md
reproduce/verify_updates.py reproduce/updates.py reproduce/check_learning.py reproduce/check_update_inputs.py
reproduce/check_submissions.py reproduce/bulletin_draws.py
reproduce/wheels/requirements-c2-linux64.lock reproduce/wheels/requirements-c2-win64.lock
experiments/revision/submit.py experiments/revision/score.py
experiments/epochs/score_exceedance.py experiments/epochs/exceedance.py experiments/epochs/exceedance.md
experiments/epochs/weighted.py experiments/epochs/deadlines.md experiments/epochs/fit.py experiments/epochs/submit.py experiments/epochs/evaluate.py experiments/epochs/deadlines.py
experiments/dst-history/train.py experiments/dst-history/archives.py experiments/dst-history/decision/prepare.py
reproduce/bulletins.py reproduce/value_rules.py reproduce/bulletin_draws.csv reproduce/schedules.py reproduce/get_updates.py
reproduce/paired_bulletins.py reproduce/check_bulletins.py reproduce/check_deadlines.py
reproduce/increment.py reproduce/check_increment.py reproduce/check_increment_inputs.py
reproduce/check_archive_bounds.py reproduce/joint.py reproduce/verify_deadlines.py
examples/archive-timing/README.md examples/archive-timing/example.json
"""
SUBSETS = {
    "replication": """audit.py base.py example.py protocol.md README.md replay.py reuse.py score.py task.py test_task.py""",
    "streams": "protocol.md support.md diagnostics.md submit.py final.json gates.json recover.py",
    "magnet": "training-label-provenance.json",
    "entry": "protocol.md alerts.py test_input.py",
    "dst-history": "lock.json decision/lock.json",
    "vintages": """protocol.md lineage.md sections.md ranges.md seal.json messages.csv
        increment.md precision.md precision.py grouping.md grouping.py check_precision.py
        README.md schema.sql asof.sql archive.py extract.py plan.py control.py study.py
        check.py ranges.py lineage.py""",
    "kp": """protocol.md holdout.md wire.md wire_notes.md clock.md shared.md shared_recovery.md
        panel.json later.json sources.json wire_sources.json wire.csv dgd_sources.json estimated.csv
        data/updates.csv data/observations.csv data-2026/observations.csv data-2026/updates.csv
        data-2026/observations.json data-2026/updates.json
        shared.py recover_joint.py check_shared.py
        audit.py availability.md availability.py build.py calibrate.py calibration.md check_availability.py
        check_calibration.py check_products.py check_wait.py check_wire.py conceal.py concealment.md
        evaluate.py fetch.py influence.md influence.py joint_stress.md later.py products.py quickstart.py stress.py
        template.py transfer.py wait.py wait.md network.md wire_build.py wire_score.py wire_fetch.py dgd.py""",
    "flare": """protocol.md curation.md panel.json sources.json forecasts.csv
       data/days.csv data/peaks.csv data/reports.csv data/xra.csv audit.py verify.py read_bulletins.py make_labels.py fetch_sources.py""",
    "learning": "protocol.md snapshots.py snapshots.json example.py offline.py predict.py score.py check.py",
    "dispatch": "protocol.md curation.md timing.md submit.py data/gfz.csv data/noaa.csv history.json",
    "outlook": """protocol.md curation.md editions.md sources.json weekly.csv weekly.py source_audit.py
       deadlines.py policies.py impact.py check.py submit.py test_submit.py README.md""",
    "evening": """design.md curation.md revisions.md editions.csv sources.json seal.json
        retrieve.py extract.py source_audit.py calendar_x.py linkage.py versions.py check_linkage.py
        issued.py score_x.py check_x.py submit.py test_submit.py""",
    "continuity": "protocol.md audit.md rules.py report.py test_rules.py version.json check_prefix.py cache.py complete-years.json complete_years.py",
    "seven": """protocol.md curation.md score.py timeline.py check.py exact.py collect.py decode.py source_audit.py listing.py links.py links.md inverse.py inverse.md check_inverse.py coherence.py test_coherence.py sources.json evening.csv""",
    "decade": """design.md curation.md verification.md audit_pairs.py check_sources.py check.py fetch_history.py messages.py
       outcomes.py pair.py study.py messages.csv messages.json sources.json data/days.csv data/digests.json
       data/observations.csv data/peaks.csv data/reports.csv data/xra.csv""",
}


def content(reference):
    names = CORE.split()
    for k, v in SUBSETS.items():
        names.extend("experiments/" + k + "/" + n for n in v.split())
    items = {n: (ROOT / n).read_bytes() for n in names}
    if len(items) != len(names):
        raise ValueError("Repeated file")
    items["README.md"] = (HERE / "PORTABLE.md").read_bytes().replace(b"](../", b"](")
    items["experiments/magnet/README.md"] = (
        "# Earlier MagNet replay\n\n"
        "The 1998-99 training-label version check is included here. "
        "For the original one-hour test and reconstruction code see the "
        "[archived MagNet study](https://github.com/ZubinZhou/SpaceWx-Bench/tree/"
        "16c2de46afe7d94895c600d3e2ce1f729c804db0/experiments/magnet).\n"
    ).encode()
    for name, info in inventory().items():
        if in_bulletin_package(name):
            b = (reference / name).read_bytes()
            if sha256(b).hexdigest() != info["sha256"]:
                raise ValueError("Changed result " + name)
            items["reference/" + name] = b
    items["SHA256SUMS"] = "".join(
        sha256(b).hexdigest() + "  " + n + "\n" for n, b in sorted(items.items())
    ).encode()
    return items


def pack(ref, dst):
    items = content(ref)
    with zipfile.ZipFile(dst, "x") as f:
        for name, data in sorted(items.items()):
            z = zipfile.ZipInfo("SpaceWx-Bench-Deadlines/" + name, (2026, 12, 13, 0, 0, 0))
            z.create_system = 3
            z.external_attr = 0o100644 << 16
            f.writestr(z, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(dst.name, len(items), dst.stat().st_size, sha256(dst.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    pack(a.reference, a.out)
