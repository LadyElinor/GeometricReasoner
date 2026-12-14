"""Cross-document suggestions only. No mutation, transitive links or assertions."""

from collections import Counter, defaultdict
from itertools import combinations

import numpy as np

from .geometry import THRESHOLD, features, score


def role_key(e):
    return tuple(tuple(a["name"] for a in e["proposition"]["arguments"][role])
                 for role in ("actor", "object"))


def exclusion(a, b):
    """Veto before scoring. Shared roles alone are insufficient."""
    if a["source"] == b["source"]:
        return "same_source"
    if a["positive"] != b["positive"]:
        return "polarity"
    if a["modals"] or b["modals"]:
        return "modal"
    if any(e["condition"] or e["requires"] or e["guards"] for e in (a, b)):
        return "conditional"
    if a["embedded"] or b["embedded"]:
        return "embedded"
    p, q = a["proposition"], b["proposition"]
    if p["opaque"] or q["opaque"] or any(len(group) != 1 for group in role_key(a)):
        return "unresolved"
    if role_key(a) != role_key(b):
        return "participants"
    if p["tense"] != q["tense"] or not p["tense"]:
        return "tense"

    def dates(event):
        return [(d["kind"], d["cue"], d["raw"]) for d in event["times"]]

    if dates(a) != dates(b):
        return "time"

    def pieces(parts):
        return [(c["role"], c["digest"]) for c in parts]

    for role in ("actor", "object"):
        left, right = (x["arguments"][role][0] for x in (p, q))
        if left["number"] != right["number"] or pieces(left["extra"]) != pieces(right["extra"]):
            return "scope"
    if pieces(p["parts"]) != pieces(q["parts"]):
        return "clause"
    return None


def compare(a, b, lookup, delta):
    reason = exclusion(a, b)
    if reason:
        return reason, None
    if a["predicate"] == b["predicate"]:
        return "same_predicate", None
    left, right = lookup(a["predicate"]), lookup(b["predicate"])
    if left is None or right is None:
        return "unknown_vector", None
    if np.array_equal(left, right):
        return "identical_vectors", None
    value = score(features(left, right), delta)
    return ("review" if value >= THRESHOLD else "below_threshold"), value


def candidates(graph):
    """The shared pool before exclusions, without a decision about equivalence."""
    buckets = defaultdict(list)
    for e in graph["events"]:
        roles = role_key(e)
        if all(roles):
            buckets[roles].append(e)
    for group in buckets.values():
        for a, b in combinations(group, 2):
            if a["source"] != b["source"] and a["predicate"] != b["predicate"]:
                yield a, b


def witness(graph, e):
    return {"id": e["id"], "source": e["source"], "origin": graph["origins"][e["source"]],
            "span": e["span"], "verb": e["verb"], "predicate": e["predicate"],
            "passage": e["passage"], "proposition": e["proposition"]["id"],
            "bindings": {k: graph["aliases"][k]["spans"] for k in e["proposition"]["bindings"]}}


def retrieve(graph, lookup, delta):
    counts, proposals = Counter(), []
    for a, b in candidates(graph):
        action, value = compare(a, b, lookup, delta)
        counts[action] += 1
        if action == "review":
            proposals.append({"score": round(value, 8), "left": witness(graph, a),
                              "right": witness(graph, b)})
    proposals.sort(key=lambda x: (-x["score"], x["left"]["id"], x["right"]["id"]))
    return {"sources": graph["sources"], "events": len(graph["events"]),
            "pairs": sum(counts.values()), "decisions": dict(counts), "review": proposals}


def blocked_examples(graph, lookup, limit=3):
    """Post-run diagnostic only. Never turn a veto into a candidate."""
    buckets = defaultdict(list)
    for e in graph["events"]:
        roles = role_key(e)
        if all(len(x) == 1 for x in roles) and not e["proposition"]["opaque"]:
            buckets[roles].append(e)
    rejected = []
    for group in buckets.values():
        for a, b in combinations(group, 2):
            if a["source"] == b["source"] or a["predicate"] == b["predicate"]:
                continue
            veto = exclusion(a, b)
            if not veto:
                continue
            u, v = lookup(a["predicate"]), lookup(b["predicate"])
            if u is None or v is None:
                continue
            rejected.append({"ids": [a["id"], b["id"]], "spans": [a["span"], b["span"]],
                             "verbs": [a["predicate"], b["predicate"]],
                             "cosine": round(float(u @ v), 8), "blocked_by": veto})
    return sorted(rejected, key=lambda x: (-x["cosine"], x["ids"]))[:limit]
