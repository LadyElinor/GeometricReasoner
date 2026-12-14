"""Replay the locked historical and news evaluations on the two original downloads."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..attribution import QUOTES, annotate
from ..context import bindings
from ..induce import parse_text
from .scoring import archive_scores, joint, proximity, trim
from .sources import HERE, LOCK, checksum, inputs, reference

REPORT = HERE.parents[1] / "reports" / "attribution.json"
FROZEN = {
    "attribution.py": "776b352694014fbb9b7a3a2b6f7d2366867f894623d553407ed55c23b21de38a",
    "transfer/sources.py": "dc0ed19803da83dff90a38ad0eff422cb39f54273c929940ad15b1db171b4b6b",
    "transfer/scoring.py": "b751639381d4700441e83215b14f355df385935ec07e942e60f281fb1d3d9801",
}


def archive(records, labels):
    first = records[:47]  # document 1 is an editorial note
    early = annotate(first)
    full = annotate(records)
    if annotate(records, withdraw=[r["id"] for r in records[47:]]) != early:
        raise ValueError("withdrawal mismatch")
    if annotate(records[::-1]) != full:
        raise ValueError("restoration mismatch")
    stats = {}
    for phase, docs, result in (("early", first, early), ("full", records, full)):
        baseline = bindings({r["id"]: parse_text(r["text"]) for r in docs})
        scores = archive_scores(docs, labels, result, baseline)
        stats[phase] = {**scores, "sha256": checksum(result),
                        "role_endpoints": len(result["roles"]),
                        "report_candidates": len(result["reports"]),
                        "kinds": dict(Counter(m["kind"] for m in result["mentions"].values()))}
    changed = []
    for key, item in early["mentions"].items():
        other = full["mentions"].get(key)
        if item["person"] != (other and other["person"]):
            changed.append(key)
    stats.update(withdrawal_verified=True, reversed_restoration_verified=True,
                 earlier_person_keys_changed=len(changed), examples_changed=changed[:5])
    return stats


def news(records, labels):
    proposed, nearest = set(), set()
    for record in records:
        source, text = record["id"], record["text"]
        result = annotate([record])
        for report in result["reports"]:
            if report["kind"] == "direct":
                speaker = result["mentions"][report["speaker"]]["span"]
                proposed.add((source, *trim(text, *report["content"]), *speaker))
        people = [(e.start_char, e.end_char) for e in parse_text(text).ents if e.label_ == "PERSON"]
        nearest.update(proximity(source, text, [m.span() for m in QUOTES.finditer(text)], people))
    common = {k[:3] for k in proposed} & {k[:3] for k in nearest}
    gold = {(s, *q["content"], *q["speaker"]) for s, qs in labels.items() for q in qs if q["speaker"]}
    methods = {"proximity": nearest, "reader": proposed}
    out = {k: {**joint(records, labels, arm), "sha256": checksum(sorted(arm))}
           for k, arm in methods.items()}
    out["shared_quotes"] = {"both_assigned": len(common),
                            "linked_in_reference": sum(q[:3] in common for q in gold),
                            "correct": {k: sum(q[:3] in common and q in arm for q in gold)
                                        for k, arm in methods.items()}}
    return out


def run(xml, txt):
    for name, expected in FROZEN.items():
        if sha256((HERE.parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen implementation changed")
    data = inputs(xml, txt)
    spec = reference(*data)
    if spec != json.loads(LOCK.read_text()):
        raise ValueError("reference changed")
    history = archive(*data[:2])
    parse_text.cache_clear()
    quotes = news(*data[2:])
    pairs = history["full"]["pairs"]["all"]
    return {"frozen": FROZEN, "reference": spec, "archive": history, "quotes": quotes,
            "passed": pairs["resolved"]["f1"] > max(pairs[k]["f1"] for k in ("exact", "previous"))
            and quotes["reader"]["joint"]["f1"] > quotes["proximity"]["joint"]["f1"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("txt", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = json.dumps(run(args.xml, args.txt), indent=2)
    if args.check:
        if json.loads(output) != json.loads(REPORT.read_text()):
            raise ValueError("attribution report differs")
        print("Reproduced archive links, signatures, withdrawals and quotation scores.")
    else:
        print(output)
