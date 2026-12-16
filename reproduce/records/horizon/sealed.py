"""The earlier choices were made before joining to later scores here."""

import json
from protocol import require, sha, HERE, csv_in


def check_plans(folder):
    b = (HERE / "choices.json").read_bytes()
    require(
        sha(b) == "c683675a94802391cc6895cdebb13b78c8101adfa9ea3293f4999dc5ec31cecb",
        "plan record",
    )
    pin = json.loads(b)
    for k, v in {
        **pin["code"],
        "sources.json": pin["source_list"],
        "lock.json": pin["lock"],
    }.items():
        require(sha((HERE / k).read_bytes()) == v, "selection source " + k)
    require(
        json.loads((folder / "plans.json").read_bytes()) == pin["choices"],
        "choice digest list",
    )
    for k, v in pin["choices"].items():
        require(sha((folder / (k + ".csv")).read_bytes()) == v, k + " changed")
    return csv_in((folder / "picks.csv").read_bytes())
