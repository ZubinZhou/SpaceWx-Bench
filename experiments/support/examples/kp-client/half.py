"""A diagnostic participant. See the accompanying guide before changing it."""


def fit(rows):
    training = list(rows)
    panel = training[0]["clock"], training[0]["lead"]
    for row in training:
        if (row["clock"], row["lead"]) != panel:
            raise ValueError("mixed training panels")
        if row["target_utc"] >= "2025" or "kp_ge_5" not in row:
            raise ValueError("training cutoff or label")
    return panel


def predict(row, panel):
    if "kp_ge_5" in row or (row["clock"], row["lead"]) != panel:
        raise ValueError("test field or panel")
    if max(row["printed_utc"], row["slot_utc"], row["evidence_utc"]) > row["issue_utc"]:
        raise ValueError("late report")
    model = float(row["native"])
    if row["kp_thirds"] == "":
        return model
    event = int(row["kp_thirds"]) >= 15
    return (model + event) / 2
