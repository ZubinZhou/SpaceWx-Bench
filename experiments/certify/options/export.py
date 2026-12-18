"""Versioned sidecar. The original training table and query IDs are unchanged."""

from support import *
from inputs import view, historical_labels
from datetime import datetime
import json


def stamp(x):
    return datetime.fromisoformat(str(x).replace("Z", "+00:00"))


def export(dest):
    dest.mkdir()
    train = []
    queries = []
    routing = []
    original = list(entrant.queries())
    for name in ["train", *entrant.PANELS]:
        training = name == "train"
        d = view("fixed", "train" if training else name.split("-")[1])
        n = len(d.target)
        assert len(d.issue) == 2 * n
        if training:
            y = historical_labels(d) >= 15
        else:
            raw = panel(BANK, name)
            for key in ["ids", "issue", "files"]:
                assert np.array_equal(getattr(raw, key), getattr(d, key))
        for i, issue in enumerate(d.issue):
            h = 24 if i < n else 48
            count = int((d.ids[i] >= 0).sum())
            if not count:
                continue
            assert np.all(d.ids[i, :count] >= 0)
            for j in range(count):
                k = d.ids[i, j]
                scheduled, printed = d.evidence[k, :2]
                age = (
                    stamp(issue) - max(stamp(scheduled), stamp(printed))
                ).total_seconds() / 3600
                assert age >= 0
                qid = (
                    hashlib.sha256(
                        f"train|{issue}|{h}|{d.files[k]}".encode()
                    ).hexdigest()[:24]
                    if training
                    else entrant.query_id(name, raw, i, j)
                )
                r = dict(
                    id=qid,
                    issue_utc=issue,
                    target_utc=d.target[i % n],
                    lead_h=h,
                    native=d.native[i],
                    bulletin_kp=d.x[i, j, 1],
                    file_id=d.files[k],
                    scheduled_utc=scheduled,
                    printed_utc=printed,
                    age_h=age,
                )
                if training:
                    train.append(dict(**r, sample_weight=1 / count, y=int(y[i % n])))
                else:
                    ref = original[len(queries)]
                    assert all(
                        str(r[f]) == str(ref[f])
                        for f in (
                            "id",
                            "issue_utc",
                            "target_utc",
                            "lead_h",
                            "native",
                            "bulletin_kp",
                        )
                    )
                    queries.append(dict(**r, split=ref["split"]))
                routing.append(dict(id=qid, panel=name, rank=j))
    assert len(set(r["id"] for r in routing)) == len(routing)
    assert len(queries) == len(original) == 29868
    by = {}
    for r in train:
        k = r["issue_utc"], r["lead_h"]
        by[k] = by.get(k, 0) + r["sample_weight"]
    assert len(by) == 3288 and all(abs(x - 1) < 1e-10 for x in by.values())
    out = {"protocol": "options-1", "issue_lead_groups": len(by), "files": {}}
    for label, rows in [
        ("train_options", train),
        ("query_options", queries),
        ("audit_rank", routing),
    ]:
        f = dest / (label + ".csv")
        save(f, rows)
        out["files"][f.name] = [len(rows), hashlib.sha256(f.read_bytes()).hexdigest()]
    (dest / "manifest.json").write_text(json.dumps(out, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    export(Path(sys.argv[1]))
