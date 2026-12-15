"""Minimal independent D6 worker for the history-only midpoint example.

The adapter calls this file as an external program. No benchmark imports or
verification columns are required. Fit nothing, and retain no test-time state.
"""
import json
import sys


def run():
    start = json.loads(sys.stdin.readline())
    task = start["task"]
    if task["older"] or task["arm"] not in ("base","plus"):
        raise ValueError("Run the two history-only arms")
    for item in start["train"]:
        if not item["latest_release"] <= item["decision_utc"] < item["target_utc"] < item["label_release"] < task["cutoff"]:
            raise ValueError("Training view")
    print('{"ready":true}',flush=True)
    for line in sys.stdin:
        record = json.loads(line)
        if ("step" in record) != (task["arm"] == "plus") or "observed" in record:
            raise ValueError("Unexpected input")
        key = [record[k] for k in ("target_utc","lead","decision_utc")]
        observation = int(record["x"])
        result = observation
        if task["arm"] == "plus" and record["pair"] == "1":
            forecast = observation + int(record["step"])
            result = (observation + forecast)/2
        print(json.dumps(dict(key=key, as_of_utc=record["latest_release"], prediction=result)),flush=True)


if __name__ == "__main__":
    run()
