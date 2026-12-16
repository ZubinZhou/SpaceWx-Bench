"""Certify the decision aid with a different solver and constraint intersection."""

from collections import Counter
from itertools import product
from math import gcd
import json
import numpy as np
from protocol import PANELS, SCOPES, RATES, require
from alternate import solar_files


def primitive(vec):
    g = gcd(*vec)
    return tuple(v // g for v in vec)


def active(normals):
    # Enumerate all feasible pairs of active constraints. Integer range
    # follows from the cubic bound on checking a cross product.
    plane = np.array([*normals, [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.int64)
    require(6 * int(np.abs(plane).max()) ** 3 < 2**62, "region precision")
    rays = set()
    for i, p in enumerate(plane[:-1]):
        v = np.cross(plane[i + 1 :], p)
        v = v[np.logical_or((v >= 0).all(axis=1), (v <= 0).all(axis=1))]
        z = np.abs(v)
        good = (z @ plane.T >= 0).all(axis=1) & (z.sum(axis=1) > 0)
        for coord in z[good].tolist():
            rays.add(primitive(coord))
    return rays


def val(x, g):
    return sum(a * b for a, b in zip(x, g, strict=True))


def orientation(u, v, p):
    return sum(
        u[i] * (v[(i + 1) % 3] * p[(i + 2) % 3] - v[(i + 2) % 3] * p[(i + 1) % 3])
        for i in range(3)
    )


def check_cell(t, case, stats):
    k = case["k"]
    planes = []
    for m in case["cuts"]:
        g = m["totals"]
        lost = m["lost"]
        require(
            len(lost) <= k
            and lost == sorted(set(lost))
            and all(0 <= i < len(t.dates) for i in lost),
            "release positions",
        )
        require(t.tot([t.dates[i] for i in lost]) == g, "regional witness")
        stats["replayed half spaces"] += 1
        planes.append(g)
    points = [tuple(v) for v in case["polygon"]]
    if any(max(v) <= 0 for v in planes):
        require(not points, "empty by certificate")
        stats["no strict solution"] += 1
        return
    alt = active(planes)
    if len(alt) < 3:
        require(not points, "zero area")
        stats["no strict solution"] += 1
        return
    require(alt == set(points) and len(points) == len(alt), "region extreme rays")
    for j, v in enumerate(points):
        require(
            all(orientation(points[j - 1], v, w) >= 0 for w in points), "vertex order"
        )
    tests = [primitive(list(map(sum, zip(*points, strict=True))))]
    for j, v in enumerate(points):
        tests.append(v)
        tests.append(primitive([a + b for a, b in zip(v, points[j - 1], strict=True)]))
    for x in set(tests):
        boundary = any(val(x, g) == 0 for g in planes)
        if boundary and x not in alt:
            # A certified edge is zero along its full span. Its lower bound
            # follows by concavity after both endpoints have been checked.
            continue
        z = t.path(x, k)[-1]
        require(z >= 0 and (z == 0) == boundary, "support at a face")
        stats["independent support values"] += 1
    stats["certified vertices"] += len(points)
    stats["full simplex" if len(points) == 3 and not planes else "some weights"] += 1


def audit(file):
    panels = solar_files()
    stats = Counter()
    entries = json.loads(file.read_bytes())
    for row, (name, scope, mode) in zip(
        entries, product(PANELS, SCOPES, ("T", "P")), strict=True
    ):
        require(
            (row["panel"], row["scope"], row["contract"]) == (name, scope, mode),
            "region axes",
        )
        obj = panels[name].build(scope, contract=mode)
        require(
            tuple(row["dates"]) == obj.dates
            and tuple(row["leads"]) == obj.leads
            and row["uses"] == sum(obj.counts),
            "region roster",
        )
        require(sorted(map(int, row["cells"])) == list(RATES), "region rates")
        for p in RATES:
            r = row["cells"][str(p)]
            require(r["k"] == len(obj.dates) * p // 100, "budget")
            check_cell(obj, r, stats)
            stats["complete weight regions"] += 1
        print("checked region", name, scope, mode, flush=True)
    return dict(stats)
