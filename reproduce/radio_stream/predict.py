"""Trusted D6 example. Read one fitting message, then predict one record at a time."""
import json
from pathlib import Path
import sys


def fit(task,train):
    # The default example has no parameters. Adapt only this function to enter
    # another method. All training labels here predate task["cutoff"].
    def predict(row):
        x=int(row["x"])
        old=next((int(row[k]) for k in ("old1","old2") if row.get(k+"_absent")=="0"),0)
        return x+old/4+int(row.get("step",0))/2
    return predict


def reference(task,train,design):
    """Optional validation using the existing independent standard-library solver."""
    from hashlib import sha256
    path=Path(__file__).resolve().parent
    if not (path/"submitted.py").is_file():
        path=path.parent/"radio_entry"
    if sha256((path/"submitted.py").read_bytes()).hexdigest()!="e51efde861406d398c05708fdde30abb1e328cc16f7a1c3a75708492148f38ad":
        raise ValueError("Wrong solver")
    sys.path.insert(0,str(path))
    import submitted
    return submitted.train_model(train,int(train[0]["lead"]),task,design in ("H","P"))


def main():
    if any(Path.cwd().iterdir()):
        raise ValueError("Worker starts with an empty working directory")
    init=json.loads(sys.stdin.readline())
    task=init["task"]
    if set(init)!={"task","train"} or set(task)!={"arm","cutoff","older"}:
        raise ValueError("Unexpected task")
    train=init["train"]
    for row in train:
        if not row["latest_release"]<=row["decision_utc"]<row["target_utc"]<row["label_release"]<task["cutoff"]:
            raise ValueError("Leakage in training history")
    engine=reference(task,train,sys.argv[1]) if len(sys.argv)>1 else fit(task,train)
    print('{"ready":true}',flush=True)
    previous=task["cutoff"]
    for line in sys.stdin:
        r=json.loads(line)
        if "observed" in r or "label_release" in r or not previous<r["decision_utc"]<r["target_utc"]:
            raise ValueError("Unexpected outcome or clock")
        previous=r["decision_utc"]
        key=[r[q] for q in ("target_utc","lead","decision_utc")]
        value=engine(r) if r["pair"]=="1" else int(r["x"])
        print(json.dumps(dict(key=key,as_of_utc=r["latest_release"],prediction=value),allow_nan=False),flush=True)


if __name__=="__main__":
    main()
