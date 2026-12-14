"""Exploratory sensitivity to repeated identities in the energy volume."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from ..context import bindings
from ..induce import parse_text
from ..participants import resolve
from .followup import LOCK, energy
from .scoring import aligned


def audit(records, labels):
    graph = resolve(records)
    old = bindings({r["id"]: parse_text(r["text"]) for r in records})
    rows = list(aligned(records, labels, graph, old))
    for item in rows:
        item["candidate"] = graph["review_links"].get(item["id"], {}).get("key")
    hits, errors = {}, {}
    for a, b in combinations(rows, 2):
        if a["source"] == b["source"]:
            continue
        left, right = a["gold"], b["gold"]
        same = left == right
        if same:
            hits.setdefault(left, Counter())["gold"] += 1
        for method in ("previous", "candidate"):
            if a[method] and a[method] == b[method]:
                if same:
                    hits[left][method] += 1
                else:
                    errors.setdefault(method, []).append([a["id"], b["id"]])
    gains = {k: v["candidate"] - v["previous"] for k, v in hits.items()}
    winner = max(gains, key=gains.get)
    return {"identities_with_cross_document_pairs": len(hits),
            "higher": sum(d > 0 for d in gains.values()),
            "lower": sum(d < 0 for d in gains.values()),
            "unchanged": sum(d == 0 for d in gains.values()),
            "largest_gain": winner,
            "net_correct_except_largest_gain": sum(gains.values()) - gains[winner],
            "macro_recall": {k: round(sum(v[k] / v["gold"] for v in hits.values()) / len(hits), 6)
                             for k in ("previous", "candidate")},
            "correct_by_person": {p: {k: v[k] for k in ("gold", "previous", "candidate")}
                                  for p, v in sorted(hits.items())}, "wrong_pairs": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("energy", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(*energy(args.energy, json.loads(LOCK.read_text())["raw"])), indent=2))
