"""Negative cases for the stream adapter. Use only in-memory copies of sealed data."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge


def digest(data):
    return sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj).encode()


def check(trial):
    source = trial / "entrant/predictions/2024-21/base.csv"
    receipt = trial / "entrant/results/receipt.json"
    official = trial / "complete.json"
    seal = trial / "seal.json"
    failed = []
    old = Path.read_bytes

    def reject(name, changes, error):
        def read(f):
            return changes[f] if f in changes else old(f)
        with patch.object(Path, "read_bytes", read):
            try:
                bridge.validate(trial)
            except ValueError as e:
                if error not in str(e):
                    raise
                failed.append(name)
                return
        raise RuntimeError("Expected rejection " + name)

    def edit(name, changes, message):
        # Recomputed digests deliberately bypass the first-line hash checks.
        raw = ("\n".join(changes)+"\n").encode()
        a = json.loads(seal.read_bytes())
        b = json.loads(receipt.read_bytes())
        c = json.loads(official.read_bytes())
        for table in (a["entries"]["entrant"]["files"],b["files"]):
            table["2024-21/base.csv"] = digest(raw)
        c["seal"] = digest(encode(a))
        reject(name,{source: raw, seal: encode(a),receipt: encode(b),official: encode(c)},message)

    lines = source.read_text(encoding="utf8").splitlines()
    need = "Key or input clock"
    reject("different seal", {seal:seal.read_bytes()+b" "}, "Digest")
    reject("different file", {source:source.read_bytes()+b" "}, "Digest")
    reject("different receipt", {receipt:b"{}"}, "receipt")
    reject("duplicate JSON", {official:b'{"x":0,"x":0}'}, "Duplicate field")
    edit("missing date",lines[:-1],"Missing prediction")
    edit("duplicate date",[lines[0], lines[2], *lines[2:]],need)
    edit("wrong schema",[lines[0]+",target_utc",*lines[1:]],"Prediction fields")
    for name, cell, new, reason in [
            ("off calendar", 0, "2024-01-04T20:00:00Z",need),
            ("wrong lead", 1, "45",need),
            ("wrong deadline", 2,"2023-12-30T23:00:00Z",need),
            ("future input", 3, "2023-12-31T23:00:01Z",need),
            ("input before release", 3, "2023-12-31T22:00:58Z",need),
            ("nonfinite", 4,"nan","twelve-place"),
            ("truncation", 4,"144.5","twelve-place"),
            ("wrong backup",4,"173.000000000000","Invalid backup")]:
        alt = lines.copy()
        i = next(j for j,x in enumerate(lines) if x.startswith("2024-02-28T")) if name=="wrong backup" else 1
        row = alt[i].split(",")
        row[cell] = new
        alt[i] = ",".join(row)
        edit(name,alt,reason)
    try:
        bridge.make_case(trial,None,None,False)
    except ValueError as e:
        if "Only fixed" not in str(e):
            raise
        failed.append("no fixed-rule declaration")
    else:
        raise RuntimeError("Undeclared rule")
    return failed


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]))))
