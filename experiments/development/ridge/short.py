"""Count shortest two-event losses with identical false targets across all five rosters.

The upper and lower certificates come from order.py. Here we only need lists
of the minimum length. This follow-up checks whether the reported witness
is unique, and whether lead-specific constancy would change that conclusion.
"""

from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import argparse
import gzip
import verify as entry
from order import tasks
from common import write, sha, need, np
from metrics import scores, alert_fields
from scan import count_by_runs
from compile_scores import compiled

ROOT = Path(__file__).resolve().parent


def candidates(d, k):
    # One or two index intervals with a total of k distinct slots.
    first = np.arange(d.n - k + 1)[:, None] + np.arange(k)
    rows = [first]
    for a in range(1, k):
        i, j = np.triu_indices(d.n - k, 0)
        rows.append(
            np.column_stack(
                (i[:, None] + np.arange(a), j[:, None] + 1 + np.arange(a, k))
            )
        )
    ix = np.vstack(rows)
    cuts = (np.diff(ix, axis=1) > 1) | (d.cuts[ix[:, 1:]] != 0)
    ix = ix[cuts.sum(1) < 2]
    need(len(ix) == count_by_runs(d.n, d.cap, d.cuts)[k].sum(), "exact size count")
    return ix


def apply(c, ix):
    score = np.broadcast_to(c.base, (len(ix),) + c.base.shape).copy()
    for j in range(ix.shape[1]):
        bits = np.zeros(len(ix), dtype=int)
        for i in range(j):
            pos = ix[:, j] - ix[:, i] - 1
            bits |= np.left_shift(1, np.minimum(pos, 13)) & (c.inc.shape[1] - 1)
        score += c.inc[ix[:, j], bits]
    return score


def solve(name, items):
    tag, d, q = items[0]
    k = 2 if name.endswith("25") else 4
    ids = candidates(d, k)
    full = len(ids)
    need(d.models[0] == "linear", "Linear")
    for i, (_, x, cut) in enumerate(items):
        need(
            np.array_equal(x.files, d.files)
            and x.models[0] == "linear"
            and np.array_equal(q[:, 0], cut[:, 0]),
            "common files and choice",
        )
        need(np.array_equal(x.p[:, :, 0], d.p[:, :, 0]), "same issuance")
        c = compiled(x, cut, combined=True) if not i else compiled(x)
        order = np.argsort(c.base[0])
        need(np.all(np.diff(c.base[0, order]) > 0), "strict nominal ranks")
        result = []
        for block in np.array_split(ids, max(1, len(ids) // 25000)):
            z = apply(c, block)
            ok = (np.diff(z[:, 0, order], axis=1) > 0).all(1)
            if not i:
                ok &= (
                    (z[:, 1, 0] - c.base[1, 0] == 2)
                    & (z[:, 2, 0] == c.base[2, 0])
                    & (z[:, 3, 0] == c.base[3, 0])
                )
            result.append(block[ok])
        ids = np.vstack(result)

    def flags(mask):
        p = scores(d, mask)[2]
        f = (p[:, 0].reshape(2, d.t) > q[:, 0, None]) & (d.y[: d.t] == 0)
        return f, alert_fields(d, p, q, combined=True)

    nom, start = flags([])
    rows = []
    for row in ids:
        m = row.tolist()
        f, end = flags(m)
        need(start.hit[0, :, 0].sum() - end.hit[0, :, 0].sum() == 2, "direct hits")
        if not np.array_equal(nom.any(0), f.any(0)):
            continue
        for _, x, cut in items:
            first = scores(x, [])[0]
            val = scores(x, m)[0]
            need((np.diff(val[np.argsort(first)]) > 0).all(), "direct order")
        rows.append(
            dict(
                panel=name,
                index=" ".join(map(str, m)),
                both_leads_same=int(np.array_equal(nom, f)),
                lost=" ".join(
                    d.target[g[0]]
                    for i, g in enumerate(start.events)
                    if start.hit[0, i, 0] and not end.hit[0, i, 0]
                ),
                new=" ".join(
                    d.target[g[0]]
                    for i, g in enumerate(start.events)
                    if not start.hit[0, i, 0] and end.hit[0, i, 0]
                ),
            )
        )
    need(rows, "witness")
    return dict(
        panel=name,
        k=k,
        total=full,
        all_orders_equal_counts=len(ids),
        all_orders_same_union=len(rows),
        same_per_lead=sum(r["both_leads_same"] for r in rows),
    ), rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for k, pin in entry.PINS.items():
            target = root / (k + ".csv")
            target.write_bytes(
                gzip.decompress((ROOT / "inputs" / (k + ".csv.gz")).read_bytes())
            )
            need(sha(target) == pin, "forecast")
        groups = tasks(SimpleNamespace(out=root))
        counts = []
        witnesses = []
        for name in ("fixed-year25", "fixed-year26"):
            info, examples = solve(name, [r for r in groups if r[1].name == name])
            print(info, flush=True)
            counts.append(info)
            witnesses.extend(examples)
        for typ, data in [("short", counts), ("short_lists", witnesses)]:
            out = a.out / (typ + ".csv")
            write(out, data)
            ref = ROOT / "results" / out.name
            if ref.exists():
                need(sha(out) == sha(ref), "counts " + typ)
