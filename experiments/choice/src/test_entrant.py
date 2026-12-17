"""Exercise the local forecast interface, including rejected submissions."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from common import HERE, need, np, read
from entrant import example, issue, prepare


def main():
    with TemporaryDirectory() as folder:
        out = Path(folder)
        data = out / "data"
        pred = out / "pred.csv"
        prepare(SimpleNamespace(out=data))
        queries = read(data / "queries.csv")
        need(
            len(queries) == 29868
            and set(queries[0])
            == {"id", "split", "issue_utc", "target_utc", "lead_h", "native", "bulletin_kp"},
            "query schema",
        )
        need(set(v["split"] for v in queries) == {"validation", "test"}, "splits")
        example(SimpleNamespace(data=data, out=pred))
        loaded, _ = issue(pred)
        with np.load(HERE / "data/histogram.npz", allow_pickle=False) as z:
            for d in loaded:
                i, j = np.nonzero(d.ids >= 0)
                need(np.allclose(d.p[i, j, -1], z[d.name], atol=1e-15, rtol=0), "example forecast")
        first = queries[0]["id"]
        bad = out / "bad.csv"
        content = pred.read_bytes()
        for key, end in [
            ("header", b"id,value\n"),
            ("Missing", b"id,p\n"),
            ("Duplicate", content + f"{first},0\n".encode()),
            ("Unknown", content + b"outside,1\n"),
            ("columns", b"id,p\nkey,0,1\n"),
        ] + [("Invalid", f"id,p\n{first},{v}\n".encode()) for v in [1.1, -0.1, "NaN", "Inf"]]:
            bad.write_bytes(end)
            try:
                issue(bad)
            except ValueError as e:
                need(key in str(e), "unexpected reason: " + str(e))
            else:
                raise ValueError("invalid entrant accepted")
    print("Verified the example and nine malformed submissions")


if __name__ == "__main__":
    main()
