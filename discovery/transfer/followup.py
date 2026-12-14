"""Measure typed review candidates and the narrower person links separately."""

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from ..context import bindings
from ..induce import parse_text
from ..participants import resolve
from .scoring import archive_scores
from .sources import HERE, archive, checked, checksum, plain

LOCK = HERE / "energy.json"
REPORT = HERE.parents[1] / "reports" / "participants.json"


def energy(path, expected):
    root = ET.fromstring(checked(path, expected))
    records, labels = [], {}
    docs = root.findall('.//{*}div[@type="document"]')[:95]
    if [int(d.get("n")) for d in docs] != list(range(1, 96)):
        raise ValueError("document order changed")
    for i, d in enumerate(docs, 1):
        if d.get("subtype") == "editorial-note":
            continue
        text, people = plain(d)
        source = f"d{i:03}"
        records.append({"id": source, "origin": "archive", "text": text})
        labels[source] = people
    return records, labels


def measure(records, labels, graph):
    aliases = bindings({r["id"]: parse_text(r["text"]) for r in records})
    result = {"documents": len(records), "sha256": checksum(graph)}
    for mode in ("candidate", "without_spelling"):
        items = {}
        for key, item in graph["mentions"].items():
            link = graph["review_links"][key]
            drop = mode == "without_spelling" and link["basis"] == "spelling_only"
            items[key] = {**item, "person": None if drop else link["key"]}
        # Project into the frozen scoring format only, never rewrite the reader.
        scored = archive_scores(records, labels, {**graph, "mentions": items}, aliases)
        if mode == "candidate":
            result.update({k: scored[k] for k in ("linked_mentions", "detected", "signatures")})
            result["pairs"] = scored["pairs"]
            for group in result["pairs"].values():
                group[mode] = group.pop("resolved")
        else:
            for name, group in scored["pairs"].items():
                result["pairs"][name][mode] = group["resolved"]
        result[mode] = {"assigned": scored["resolved"], "examples": scored["examples"]}
    return result


def trial(records, labels):
    early = [r for r in records if int(r["id"][1:]) <= 48]
    before = resolve(early)
    full = resolve(records)
    if before != resolve(records, retain=[r["id"] for r in early]):
        raise ValueError("snapshot mismatch")
    if full != resolve(records[::-1]):
        raise ValueError("reversed restoration differs")
    result = {"early": measure(early, labels, before), "full": measure(records, labels, full),
              "withdrawal_verified": True, "restoration_verified": True}
    parse_text.cache_clear()
    return result


def run(xml, other):
    lock = json.loads(LOCK.read_text())
    docs, labels = energy(other, lock["raw"])
    if checksum(docs) != lock["records"] or checksum(labels) != lock["labels"]:
        raise ValueError("energy reference mismatch")
    return {"energy_lock": lock, "energy": trial(docs, labels),
            "exposed_panama": trial(*archive(xml))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("energy", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.xml, args.energy)
    if args.check:
        if result != json.loads(REPORT.read_text()):
            raise ValueError("participant scores differ")
        print("Reproduced candidate and identity comparisons on both volumes.")
    else:
        print(json.dumps(result, indent=2))
