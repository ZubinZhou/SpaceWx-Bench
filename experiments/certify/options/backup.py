"""Separate ranking intervention from ordinary CSV submissions."""

from support import *


def run(data, pred, out):
    out.mkdir()
    ranks = {r["id"]: int(r["rank"]) for r in read(data / "audit_rank.csv")}
    ids = {r["id"] for r in entrant.queries()}
    baseline, age = [pred / (x + ".csv") for x in ("base", "age")]
    for path in (baseline, age):
        validate("KP", ids, path)
    a, b = [{r["id"]: r["p"] for r in read(f)} for f in [baseline, age]]
    hybrid = out / "hybrid.csv"
    save(hybrid, [dict(id=i, p=b[i] if ranks[i] else a[i]) for i in sorted(ids)])
    validate("KP", ids, hybrid)
    old = read(cert / "shared/protocols.csv")
    for label, right in [("hybrid", hybrid), ("ordinary", age)]:
        evidence = []
        summary = []
        calls = []
        for t in kp([baseline, right]):
            ev = t.events
            d = ev.st.d
            if label == "hybrid":
                assert np.array_equal(d.p[:, [0, 4], 6], d.p[:, [0, 4], 7])
                assert np.array_equal(ev.alert[:, [0, 4], 6], ev.alert[:, [0, 4], 7])
                assert np.array_equal(np.array(t.q)[:, 6], np.array(t.q)[:, 7])
                assert t.direct([])["entry"] == t.direct([])["other"]
            play = player(t, True)
            hits, neg = scoring(t, True)
            for key in ["H", "U"]:
                rows = pairs(
                    t,
                    objective(hits, neg, t, key),
                    play,
                    key,
                    [(6, 7)] if label == "hybrid" else None,
                )
                for r in rows:
                    r.update(calendar=t.calendar)
                    if label == "hybrid":
                        assert r["intact"] == 0
                        for end in ["low", "high"]:
                            lost = tuple(map(int, r[end + "_ids"].split()))
                            mask = np.isin(d.ids, lost) | (d.ids < 0)
                            rank = np.where((~mask).any(1), (~mask).argmax(1), 4)
                            ix = np.arange(len(rank))
                            assert not np.isin(
                                np.column_stack([d.ids, np.full(len(rank), -1)])[
                                    ix, rank
                                ],
                                lost,
                            ).any()
                            acts = ev.alert[ix, rank, 6:8]
                            for u in np.flatnonzero(acts[:, 0] != acts[:, 1]):
                                assert 0 < rank[u] < 4
                                calls.append(
                                    dict(
                                        period=t.period,
                                        key=key,
                                        end=end,
                                        issue=d.issue[u],
                                        target=d.target[u],
                                        lead=d.lead[u],
                                        rank=rank[u],
                                        file=t.files[d.ids[u, rank[u]]],
                                        first=int(acts[u, 0]),
                                        second=int(acts[u, 1]),
                                    )
                                )
                            for name, vals in zip(["H", "S", "F"], play(lost)):
                                (
                                    r[end + "_" + name + "_a"],
                                    r[end + "_" + name + "_b"],
                                ) = vals[6:8]
                if label == "ordinary":
                    ref = [
                        x
                        for x in old
                        if x["period"] == t.period
                        and x["chain"] == "1"
                        and x["key"] == key
                    ]
                    comp = lambda x: (
                        x["a"],
                        x["b"],
                        int(x["low"]),
                        int(x["high"]),
                        int(x["independent"]),
                    )
                    assert len(ref) == 15 and {comp(x) for x in ref} == {
                        comp(x) for x in rows if {x["a"], x["b"]} <= set(t.names[:6])
                    }
                    summary.append(
                        dict(
                            period=t.period,
                            key=key,
                            independent=roster(t.names, rows, "independent"),
                            shared=roster(t.names, rows, "low"),
                        )
                    )
                evidence += rows
        save(
            out / (label + ".csv" if label != "hybrid" else "backup_pairs.csv"),
            evidence,
        )
        if label == "hybrid":
            save(out / "changed_alerts.csv", calls)
            print(
                [(x["period"], x["key"], x["low"], x["high"]) for x in evidence],
                flush=True,
            )
        else:
            save(out / "ordinary_summary.csv", summary)
            print(summary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
