"""Create the table of predeclared stability screens."""

from blocks import read, write, out, B, blocks
from collections import defaultdict
from statistics import median


def main():
    rows = read(out / "blocks.csv")
    omit = read(out / "delete.csv")
    groups = defaultdict(lambda: defaultdict(list))
    gaps = defaultdict(list)

    def key(r):
        return (r["task"], r["metric"], r["period"], r["a"], r["b"])

    for r in rows:
        pair = key(r)
        assert int(r["strict_a"]) + int(r["strict_b"]) <= B
        for kind in ["all", r["kind"]]:
            groups[(r["task"], r["metric"], kind)][pair].append(r)
    for r in omit:
        gaps[key(r)].append(float(r["new_lower"]))
    result = []
    for (t, metric, kind), a in groups.items():
        if kind == "ambiguous":
            continue
        lead = [k for k in a if a[k][0]["kind"] != "ambiguous"]
        assert all([int(r["length"]) for r in a[k]] == blocks for k in a)

        def pass_rate(k, i, col="strict_a"):
            return int(a[k][i][col]) * 100 >= 95 * B

        def every(k):
            return all(pass_rate(k, i) for i in range(3))

        def nonzero(k):
            return min(gaps[k]) > 0

        result.append(
            dict(
                task=t,
                metric=metric,
                group=kind,
                pairs=len(a),
                strict=len(lead),
                intact27=sum(pass_rate(k, 0, "intact_a") for k in lead),
                pass27=sum(pass_rate(k, 0) for k in lead),
                pass7=sum(pass_rate(k, 1) for k in lead),
                pass54=sum(pass_rate(k, 2) for k in lead),
                all_lengths=sum(every(k) for k in lead),
                all_deletions=sum(nonzero(k) for k in lead),
                both=sum(every(k) and nonzero(k) for k in lead),
                median_retained27=median([int(a[k][0]["strict_a"]) for k in lead])
                if lead
                else "",
            )
        )
    assert sum(r["pairs"] for r in result if r["group"] == "all") == 366
    assert sum(r["strict"] for r in result if r["group"] == "all") == 132
    write("summary", result)


if __name__ == "__main__":
    main()
