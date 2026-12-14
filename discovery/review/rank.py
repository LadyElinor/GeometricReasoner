"""Rank related passages before the existing equivalence veto. No graph writes."""

import json
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from ..context import construct
from ..induce import digest
from ..similarity.geometry import normalized
from ..similarity.reader import candidates, exclusion, role_key, witness

ARMS = ("predicate", "row", "context", "structured")


def fingerprint(graph):
    return digest(json.dumps(graph, sort_keys=True, separators=(",", ":")))


def snapshot(records, retain=None, withdraw=()):
    """Select available sources before parsing, binding, sampling or embedding."""
    ids = {r["id"] for r in records}
    if len(ids) != len(records):
        raise ValueError("duplicate document")
    keep = ids if retain is None else set(retain)
    if not (keep | set(withdraw)) <= ids:
        raise ValueError("unknown source")
    allowed = keep - set(withdraw)
    docs = sorted((r for r in records if r["id"] in allowed), key=lambda r: r["id"])
    return construct(docs), {r["id"]: r["text"] for r in docs}


def fields(event, texts):
    """Untruncated proposition fields for display and optional table encoders."""
    a, b = event["span"]
    actor, obj = role_key(event)
    return {"predicate": event["predicate"], "actor": " | ".join(actor),
            "object": " | ".join(obj), "positive": str(event["positive"]),
            "modal": " ".join(event["modals"]), "embedded": str(event["embedded"]),
            "condition": event["condition"] or "", "requires": str(bool(event["requires"])),
            "time": " | ".join(d["raw"] for d in event["times"]),
            "sentence": texts[event["source"]][a:b]}


def rows_for(events, texts, lookup):
    # Cache only inside one selected snapshot.
    @lru_cache(maxsize=4096)
    def mean(text):
        words = (lookup(t) for t in re.findall(r"\w+", text.casefold()))
        known = [x for x in words if x is not None]
        if known:
            v = np.sum(known, axis=0)
            if np.linalg.norm(v) > 1e-12:
                return normalized(v)
        return None

    rows = {}
    for event in events:
        f = fields(event, texts)
        verb = lookup(f["predicate"])
        if verb is None:
            continue
        blocks = [mean(f[k]) for k in ("actor", "object", "sentence")]
        row = normalized(np.concatenate([verb, *(np.zeros_like(verb) if b is None else b
                                                for b in blocks)]))
        rows[event["id"]] = (verb, row)
    return rows


def profiles(rows, anchors):
    """Coordinates relative to the sampled rows. Constant responses abstain."""
    if len(anchors) < 2:
        return {}
    basis = np.stack([rows[k][1] for k in anchors])
    matrix = np.stack([r for _, r in rows.values()]) @ basis.T
    matrix -= matrix.mean(axis=1, keepdims=True)
    return {key: normalized(v) for key, v in zip(rows, matrix, strict=True)
            if np.linalg.norm(v) > 1e-12}


def explicit(pair):
    return all(not e["proposition"]["opaque"] and all(len(x) == 1 for x in role_key(e))
               for e in pair)


def rank(graph, texts, lookup, seed=42):
    """Return audit information and scored occurrences. Labels never enter ranking."""
    if graph["sources"] != {k: digest(v) for k, v in texts.items()}:
        raise ValueError("snapshot mismatch")
    before = fingerprint(graph)
    pairs = list(candidates(graph))
    needed = {e["id"] for pair in pairs for e in pair}
    sampled = sorted(graph["events"], key=lambda e: digest(f'{seed}|{e["id"]}'))[:128]
    needed.update(e["id"] for e in sampled)
    rows = rows_for((e for e in graph["events"] if e["id"] in needed), texts, lookup)
    anchors = [e["id"] for e in sampled if e["id"] in rows]
    frame = profiles(rows, anchors)
    scores = {}
    reasons = Counter()
    for pair in pairs:
        ids = tuple(sorted(e["id"] for e in pair))
        i, j = ids
        veto = exclusion(*pair)
        reasons[veto or "clear"] += 1
        if i not in rows or j not in rows:
            continue
        predicate, row = (float(x @ y) for x, y in zip(rows[i], rows[j], strict=True))
        context = (row + float(frame[i] @ frame[j])) / 2 if i in frame and j in frame else row
        scores[ids] = {"predicate": round(predicate, 8), "row": round(row, 8),
                       "context": round(context, 8), "explicit": explicit(pair), "veto": veto}
    if fingerprint(graph) != before:
        raise ValueError("graph mutated during retrieval")
    return {"seed": seed, "anchors": anchors, "graph_sha256": before,
            "sources": graph["sources"], "origins": graph["origins"],
            "pool": len(pairs), "scored": len(scores), "exclusions": dict(reasons)}, scores


def top(scores, method, limit=5):
    if limit < 0 or method not in ARMS:
        raise ValueError("invalid review request")

    def key(ids):
        item = scores[ids]
        if method == "structured":
            return (not item["explicit"], -item["context"], ids)
        return (-item[method], ids)

    return sorted(scores, key=key)[:limit]


def review(graph, texts, scores, method, limit=5):
    events = {e["id"]: e for e in graph["events"]}

    def side(k):
        e = events[k]
        return {**witness(graph, e), **fields(e, texts)}

    return [{**scores[ids], "left": side(ids[0]), "right": side(ids[1])}
            for ids in top(scores, method, limit)]
