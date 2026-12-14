"""Independent integration example. Give one vote to each task on prior loss."""
import json
from math import fsum
import sys


def choose(history, key):
    outcomes = {}
    for _, a, b, model, status, _, _, task, _, _, d, w in history["rows"]:
        if [a, b, model, status] == key:
            outcomes.setdefault(task, []).append(d-w)
    votes = [fsum(v) for v in outcomes.values()]
    return format(sum(1 if x < 0 else .5 if x == 0 else 0 for x in votes)/len(votes)
                  if votes else .5, ".20f")


if __name__ == "__main__":
    data = json.load(sys.stdin)
    print(json.dumps(dict(year=data["history"]["year"],
                          p_D=[choose(data["history"], k) for k in data["keys"]])))
