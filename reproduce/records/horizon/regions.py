"""Compile all strict preferences for three equal-count leads.

The intersection only answers the sign question. Use the exact scorer for a
worst-case score or a different margin. Coordinates are integer rays.
"""

from math import gcd
from protocol import SCOPES, RATES, dump, write, require
from radio import all_panels
from sealed import check_plans

SIMPLEX = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]


def dot(a, b):
    return sum(v * w for v, w in zip(a, b, strict=True))


def ray(q):
    scale = gcd(*q)
    require(min(q) >= 0 and scale > 0, "nonzero direction")
    return tuple(v // scale for v in q)


def center(vertices):
    return ray([sum(v) for v in zip(*vertices, strict=True)])


def clip(vertices, normal):
    result = []
    for i, x in enumerate(vertices):
        y = vertices[i - 1]
        u, v = dot(x, normal), dot(y, normal)
        if u * v < 0:
            result.append(
                ray([abs(u) * a + abs(v) * b for a, b in zip(y, x, strict=True)])
            )
        if u >= 0:
            result.append(x)
    return list(dict.fromkeys(result))


def compile_cell(t, k):
    require(
        t.m == 3 and len(set(t.counts)) == 1 and not t.cap, "three equal-count axes"
    )
    poly = SIMPLEX.copy()
    rules = {}
    cache = {}

    def minimum(q):
        if q not in cache:
            path, ids = t.solve(q, k, trace=True)
            joint = t.replay(ids)
            require(dot(q, joint) == path[-1], "support")
            cache[q] = (path[-1], joint, ids)
        return cache[q]

    def add(q):
        v, g, ids = minimum(q)
        require(v <= 0 and g not in rules, "fresh half space")
        rules[g] = ids
        return clip(poly, g) if any(x > 0 for x in g) else []

    if k == t.n:
        mask = tuple(range(t.n))
        require(t.replay(mask) == (0, 0, 0), "null update")
        rules[(0, 0, 0)] = mask
        poly = []
    elif minimum((1, 1, 1))[0] <= 0:
        poly = add((1, 1, 1))
    while len(poly) >= 3:
        for x in poly:
            if minimum(x)[0] < 0:
                poly = add(x)
                break
        else:
            # The closed polygon has been certified. Check whether a strict
            # zero also touches only a vertex, an original side, or all of it.
            faces = [
                center(poly),
                *[center([x, poly[i - 1]]) for i, x in enumerate(poly)],
                *poly,
            ]
            for x in faces:
                if any(dot(x, g) == 0 for g in rules):
                    continue
                value = minimum(x)[0]
                require(value >= 0, "nonnegative on the polygon")
                if value == 0:
                    poly = add(x)
                    if not poly:
                        break
            break
    return dict(
        k=k,
        polygon=poly if len(poly) > 2 else [],
        cuts=[dict(totals=g, lost=ids) for g, ids in rules.items()],
    )


def build(folder, dest):
    check_plans(folder)
    panels = []
    for panel, s in all_panels().items():
        for scope in SCOPES:
            for model, board in zip(("T", "P"), s.boards(scope), strict=True):
                cases = {str(p): compile_cell(board, board.n * p // 100) for p in RATES}
                panels.append(
                    dict(
                        panel=panel,
                        scope=scope,
                        contract=model,
                        leads=board.leads,
                        dates=board.ids,
                        uses=board.uses,
                        cells=cases,
                    )
                )
                print(
                    "regions",
                    panel,
                    scope,
                    model,
                    "cuts",
                    sum(len(z["cuts"]) for z in cases.values()),
                    flush=True,
                )
    return write(dest / "regions.json", dump(panels))
