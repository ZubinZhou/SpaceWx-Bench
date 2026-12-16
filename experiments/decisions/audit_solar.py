"""Independent reverse recursion over report identities and half-unit losses."""

from pathlib import Path
import csv
import sys
import io
import zipfile
import numpy as np

base = Path(__file__).resolve().parents[2]
profiles = [(1, 1, 1), (3, 1, 1), (1, 3, 1), (1, 1, 3)]
axes = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]


def reverse(g, delta):
    # At date i decide to cancel. Amend only later reports still received.
    # Future bit 1 indicates received. The last column has no budget cap.
    n = len(g)
    k = n // 4
    assert int(np.abs(g).sum() + np.abs(delta).sum()) < 10**8
    f = np.full((8, k + 2), 10**9, dtype=np.int32)
    f[0] = 0
    tmp = np.empty_like(f)
    for a, b in zip(g[::-1], delta[::-1]):
        tmp[1::2] = np.minimum(f[:4], f[4:]) + a
        z = f + b[:, None]
        tmp[::2, 0] = 10**9
        tmp[::2, 1:-1] = np.minimum(z[:4, :-2], z[4:, :-2])
        tmp[::2, -1] = np.minimum(z[:4, -1], z[4:, -1])
        f, tmp = tmp, f
    return f.min(0)


def raw(rows, truth, scope):
    count = np.zeros(3, int)
    dates = {}
    groups = {}
    for r in rows:
        j = int(r["step"]) - 1
        y = truth.get(r["target"])
        if y is not None:
            count[j] += 1
        if r["active"] == "0":
            continue
        rep = r["forecast"]
        dates[rep] = r["day"]
        prev = r["history"]
        if prev and prev not in dates:
            from datetime import date, timedelta

            dates[prev] = str(date.fromisoformat(r["day"]) - timedelta(days=j + 1))
        if y is None:
            continue
        x, f = int(r["x"]), int(r["raw"])
        trend = x - 2 * int(r["prior"]) if prev else 0
        sign = trend * (f - x)
        mid = (x + f) // 2
        pred = f if sign > 0 else x if sign < 0 else mid
        assert pred == int(r["direction"])
        groups.setdefault(rep, {})[j] = (
            abs(x - y) - abs(pred - y),
            prev,
            abs(pred - y) - abs(mid - y),
        )
    keys = sorted(
        [r for r in dates if scope == "calendar" or len(groups.get(r, {})) == 3],
        key=dates.get,
    )
    index = {k: i for i, k in enumerate(keys)}
    n = len(keys)
    if scope == "triples":
        count[:] = n
    value = np.zeros((n, 3), int)
    cost = np.zeros((n, 8, 3), int)
    edges = []
    for i, k in enumerate(keys):
        for j, (v, r, a) in groups.get(k, {}).items():
            value[i, j] = v
            if r in index:
                s = index[r]
                assert 1 <= i - s <= 3
                edges.append((s, i, j, a))
                for state in range(8):
                    if state & (1 << (i - s - 1)):
                        cost[s, state, j] += a
    return count, value, cost, edges


def audit(path):
    with (path / "minima.csv").open() as f:
        lines = list(csv.reader(f))[1:]
    assert len(lines) == 480
    data = {tuple(r[:5]): list(map(int, r[5:])) for r in lines}
    with (
        zipfile.ZipFile(base / "horizon/SpaceWx-Bench-Records.zip") as z,
        zipfile.ZipFile(io.BytesIO(z.read("inputs.zip"))) as archive,
    ):

        def read(k):
            return csv.DictReader(io.StringIO(archive.read(k + ".csv").decode()))

        truth = {r["day"]: 2 * int(r["flux"]) for r in read("target") if r["flux"]}
        for panel in ("N96", "B01", "B13", "N15", "N24"):
            for scope in ("triples", "calendar"):
                count, v, a, edges = raw(read(panel + "-base"), truth, scope)
                n = len(v)
                for mode in ("next", "never"):
                    never = mode == "never"
                    bounds = {}
                    for q in axes + profiles:
                        g = v @ q
                        harm = g - a[:, 7] @ q if never else g
                        ordered = np.r_[
                            0, np.cumsum(sorted(np.maximum(harm, 0), reverse=True))
                        ]
                        curve = reverse(g, a @ q) if never else g.sum() - ordered
                        bounds[q] = curve
                        if q in axes:
                            continue
                        for pct in (0, 1, 5, 10, 25, 100):
                            k = n * pct // 100
                            ix = k if pct != 100 else -1
                            missing = {((2 * i + 1) * n) // (2 * k) for i in range(k)}
                            known = sum(x for j, x in enumerate(g) if j not in missing)
                            if never:
                                known += sum(
                                    h * q[j]
                                    for s, i, j, h in edges
                                    if s in missing and i not in missing
                                )
                            result = [
                                n,
                                k,
                                2 * (count @ q),
                                g.sum(),
                                curve[ix],
                                sum(q[j] * bounds[c][ix] for j, c in enumerate(axes)),
                                g.sum() - ordered[k],
                                known,
                            ]
                            key = panel, scope, mode, "".join(map(str, q)), str(pct)
                            assert data.pop(key) == result, (key, result)
    assert not data
    with (path / "choices.csv").open() as f:
        choices = list(csv.reader(f))[1:]
    assert len(choices) == 4320
    seen = set()
    values = {tuple(r[:5]): list(map(int, r[7:])) for r in lines}
    for r in choices:
        key = tuple(r[:7])
        assert key not in seen
        seen.add(key)
        denom, _, v, *est = values[key[:5]]
        threshold = {"0.0": 0, "0.1": 1, "0.5": 5}[r[5]] * denom
        x = est[["independent", "additive", "known"].index(r[6])]
        outcome = {
            (True, True): "pass",
            (True, False): "false_reject",
            (False, True): "false_pass",
            (False, False): "reject",
        }[10 * v > threshold, 10 * x > threshold]
        assert outcome == r[9]
        margin = abs(10 * v - threshold) / (10 * denom) if "false" in outcome else 0
        np.testing.assert_allclose(
            [v / denom, x / denom, margin],
            list(map(float, [r[7], r[8], r[10]])),
            atol=6e-10,
            rtol=0,
        )
    print("Reverse-time audit passed for 480 minima, known masks and 4320 decisions.")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
