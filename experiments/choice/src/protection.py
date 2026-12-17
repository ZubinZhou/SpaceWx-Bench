"""Retrospective file protection for Brier winners versus individual warnings.

A file in a protection set is forbidden to fail. The original deletion budget
and the original meaning of a gap still apply. The sets use outcomes.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from common import HERE, load, need, np, read, save, sha, write
from concentration import covering, unpack
from dp_adapter import Problem, bounds, negative
from events import encode_mask, event_map
from metrics import alert_fields, outcomes, panel, position, runs, scores
from seventh import add


def local_failures(d, q, selected):
    ix = np.arange(2 * d.t)

    def measure(mask):
        pos = position(d, mask)
        return alert_fields(d, d.p[ix, pos], q, combined=True, index=pos)

    full = measure([])
    flags = d.p > np.repeat(q, d.t, axis=0)[:, None, :]
    collected = {m: set() for m in selected}
    terms = defaultdict(lambda: np.zeros(d.m, dtype=np.int64))

    def collect(start, lost, failed):
        for m in selected:
            # Only inclusion-minimal local failures are needed for the cover.
            # No monotonicity of predictions is assumed.
            seen = []
            for i in np.flatnonzero(failed[:, m]):
                mask = frozenset(map(int, start + np.flatnonzero(lost[i])))
                if any(j <= mask for j in seen):
                    continue
                need(0 < len(mask) <= d.cap and runs(d, mask) <= 2, "invalid local witness")
                seen.append(mask)
                collected[m].add(tuple(sorted(mask)))

    for i, g in enumerate(full.events):
        _, parts = event_map(d, q, g, full.first[0, i], flags, collect)
        for key, value in parts.items():
            terms[key] += value[1]
    for m in selected:
        for mask in collected[m]:
            need((full.hit[0, :, m] & ~measure(mask).hit[0, :, m]).any(), "event cover replay")
    return measure, full, terms, collected


def matrix(masks):
    rows = []
    for mask in sorted(masks, key=lambda v: (len(v), v)):
        # Consecutive indices spanning a clock cut can be encoded as one
        # interval for incidence only. Feasibility is checked on actual slots.
        i = mask[0]
        k = next((j for j, x in enumerate(mask) if x != i + j), len(mask))
        j = mask[k] if k < len(mask) else 0
        row = (i, k, j, len(mask) - k, 0, 0)
        need(unpack(row) == mask, "interval encoding")
        rows.append(row)
    return np.asarray(rows, dtype="<i8").reshape(-1, 6)


def protected_worst(d, full, terms, m, protected):
    # A penalty greater than the entire event count enforces survival. This
    # does not remove positions or allow a run through a protected file.
    w = {k: -int(v[m]) for k, v in terms.items() if k and v[m]}
    for j in protected:
        w[j,] = w.get((j,), 0) + full.n + 1
    p = Problem(tuple(map(str, d.files)), int(terms[()][m]), w)
    val, mask = bounds(
        negative(p), [d.cap], limits=[2], cuts=list(map(int, np.flatnonzero(d.cuts)))
    )[d.cap, 2]
    need(not set(protected).intersection(mask), "violated protection")
    return -val, mask


def remaining(mat, protected):
    a, b, c, e = mat.T[:4]
    keep = np.ones(len(mat), bool)
    for x in protected:
        keep &= ~(((a <= x) & (x < a + b)) | ((c <= x) & (x < c + e)))
    return int(keep.sum())


def both(d, mat, warn):
    # Add each rank constraint to the minimal event constraints, then solve
    # the combined problem. A lower bound of k disjoint lists needs k files.
    _, _, cover, pack, steps = covering(d.n, np.vstack((warn, mat)))
    need(remaining(mat, cover) == remaining(warn, cover) == 0, "combined cover")
    return cover, pack, steps


def study(a, row, seal, policies):
    name = row["panel"]
    d = outcomes(panel(a.bank, name))
    tag = name + "-" + row["roster"]
    fam = name.split("-")[0]
    if row["roster"] == "7":
        add(d)
        q = np.asarray(policies[fam]["thresholds"])
        chosen = policies[fam]["choice"]["nominal"]
    else:
        q = np.asarray(seal[fam]["thresholds"]["5"])
        chosen = seal[fam]["choice"]["nominal"]
    rank = list(map(int, row["cover_ids"].split()))
    mat = np.fromfile(a.concentration / "raw" / (tag + "-switch.bin"), dtype="<i8").reshape(-1, 6)
    need(len(mat) == int(row["lists"]) and remaining(mat, rank) == 0, "winner cover")
    old = d.models.index(row["old"])
    sel = sorted({old, d.models.index(chosen)})
    measure, full, terms, masks = local_failures(d, q, sel)
    records = []
    audit = {}
    for m in sel:
        warn = matrix(masks[m])
        _, _, protection, pack, steps = covering(d.n, warn)
        n, mask = protected_worst(d, full, terms, m, rank)
        need(protected_worst(d, full, terms, m, protection)[0] == 0, "incomplete event cover")
        joint, packing, jsteps = both(d, mat, warn)
        after = measure(mask)
        lost = full.hit[0, :, m] & ~after.hit[0, :, m]
        gained = ~full.hit[0, :, m] & after.hit[0, :, m]
        b, den, _ = scores(d, mask)
        need(np.argmin(b) == old and lost.sum() == n, "rank-preserving replay")
        model = d.models[m]
        records.append(
            dict(
                panel=name,
                roster=d.m,
                old=d.models[old],
                chosen=chosen,
                service=model,
                nominal=int(full.hit[0, :, m].sum()),
                events=full.n,
                switches=len(mat),
                rank_k=len(rank),
                rank_ids=encode_mask(rank),
                worst_lost=n,
                removed=len(mask),
                index=encode_mask(mask),
                after=int(after.hit[0, :, m].sum()),
                gained=int(gained.sum()),
                lost_utc=" ".join(
                    str(d.target[g[0]]) for j, g in enumerate(full.events) if lost[j]
                ),
                winner_brier=b[old] / den,
                local_masks=len(warn),
                warning_k=len(protection),
                warning_ids=encode_mask(protection),
                disjoint=len(pack),
                steps=steps,
                remaining_switches=remaining(mat, protection),
                both_k=len(joint),
                both_ids=encode_mask(joint),
                both_disjoint=len(packing),
                both_steps=jsteps,
            )
        )
        audit[tag + "-" + model] = dict(
            local=sorted(masks[m]), disjoint=pack, joint_disjoint=packing
        )
        print(
            tag,
            model,
            "rank",
            len(rank),
            "lost",
            n,
            "warning",
            len(protection),
            "disjoint",
            len(pack),
            "both",
            len(joint),
            "steps",
            steps,
            jsteps,
            flush=True,
        )
    return records, audit


def main(a):
    a.out.mkdir(parents=True)
    seal = load(a.seal)
    need(seal["pins"] == sha(a.bank / "pins.json"), "seal")
    policies = load(a.roster / "seventh.json")
    rows = []
    audit = {}
    for v in read(a.concentration / "concentration.csv"):
        if v["winner"] == "all" and float(v["delta"]) == 0:
            records, proof = study(a, v, seal, policies)
            rows += records
            audit.update(proof)
    write(a.out / "protection.csv", rows)
    save(a.out / "protection.json", audit)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["bank", "concentration", "out"]:
        p.add_argument(k, type=Path)
    p.add_argument("--roster", type=Path, default=HERE / "results")
    p.add_argument("--seal", type=Path, default=HERE / "results/seal.json")
    main(p.parse_args())
