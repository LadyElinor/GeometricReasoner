"""Authored calibration and independent scoring code for the frozen controls."""

import json
from collections import Counter
from pathlib import Path

import numpy as np

from ..context import construct
from .geometry import THRESHOLD, allow_update, features, fit, vectors
from .reader import compare

HERE = Path(__file__).parent


def controls():
    splits = json.loads((HERE / "controls.json").read_text())
    seen = set()
    for name in ("fit", "protect", "validation", "test"):
        current = {w for row in splits[name] for w in row[1:4]}
        if not current or current & seen:
            raise ValueError("overlapping or empty verb split")
        seen.update(current)
    return splits


def matrix(rows, lookup):
    pairs = [(a, b) for _, a, pos, neg, _ in rows for b in (pos, neg)]
    data = []
    for a, b in pairs:
        x, y = lookup(a), lookup(b)
        if x is None or y is None:
            raise ValueError("control missing from vocabulary")
        data.append(features(x, y))
    return np.stack(data), np.tile([1., 0.], len(rows))


def measure(x, delta):
    values = (x[:, 1] + x @ delta).reshape(-1, 2)
    return {"true_positives": int(sum(values[:, 0] >= THRESHOLD)),
            "false_positives": int(sum(values[:, 1] >= THRESHOLD)),
            "rank_wins": int(sum(values[:, 0] > values[:, 1] + 1e-12)),
            "ties": int(sum(abs(values[:, 0] - values[:, 1]) <= 1e-12)),
            "triples": len(values)}


def calibrate(training, protected, validation, lookup):
    x, y = matrix(training, lookup)
    keep, _ = matrix(protected, lookup)
    val, _ = matrix(validation, lookup)
    raw = np.zeros(x.shape[1])
    free, free_diag = fit(x, y, keep[:0])
    free_diag["max_drift"] = float(np.max(abs(keep @ free)))
    limited, diag = fit(x, y, keep)
    versions = {"cosine": raw, "free": free, "protected": limited}
    results = {k: measure(val, d) for k, d in versions.items()}
    selected = "protected" if allow_update(results["cosine"], results["protected"],
                                            diag["max_drift"]) else "cosine"
    collisions = [[a, b, c] for i, (_, a, b, c, _) in enumerate(training)
                  if np.array_equal(x[2*i], x[2*i+1])]
    return versions, {"fit": {"free": free_diag, "protected": diag, "collisions": collisions},
                      "validation": results, "selected": selected}


def parsed_controls(rows):
    documents = [{"id": f"{i}-{j}", "origin": f"{i}-{j}", "text": f"{s} {verb} {obj}."}
                 for i, (s, a, b, c, obj) in enumerate(rows)
                 for j, verb in enumerate((a, b, c))]
    graph = construct(documents)
    return {e["source"]: e for e in graph["events"] if not e["embedded"]}


def evaluate(size):
    split = controls()
    lookup = vectors(size)
    versions, result = calibrate(split["fit"], split["protect"], split["validation"], lookup)
    delta = versions[result["selected"]]
    test, _ = matrix(split["test"], lookup)
    result["test"] = {name: measure(test, d) for name, d in versions.items()}
    events = parsed_controls(split["test"])
    counts = [Counter(), Counter()]
    trace = []
    for i, row in enumerate(split["test"]):
        decisions = []
        for j in (1, 2):
            a, b = events.get(f"{i}-0"), events.get(f"{i}-{j}")
            if not a or not b or a["predicate"] != row[1] or b["predicate"] != row[j+1]:
                action, value = "parse", None
            else:
                action, value = compare(a, b, lookup, delta)
            counts[j-1][action] += 1
            decisions.append([action, round(value, 8) if value is not None else None])
        trace.append({"verbs": row[1:4], "related": decisions[0], "distractor": decisions[1]})
    result["parsed"] = {"related": dict(counts[0]), "distractor": dict(counts[1]), "trace": trace}
    return result, lookup, delta
