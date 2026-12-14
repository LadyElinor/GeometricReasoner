"""Reproduce a single volume without sharing surname candidates across archives."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..identity import analyze
from .followup import energy
from .individual import arms
from .sources import HERE, checksum

LOCKS = {"identity.py": "b275965641c017806a03a8a144b6682607cb4b85996238a83b62566b0fb84484",
         "transfer/individual.py": "1dff945410dbe08bef41fc81439c3db4d1b731b15eb89f2afb581ce6af4bd6c3"}
NEW = json.loads((HERE / "identity.json").read_text())
SOURCES = {**NEW, "energy": json.loads((HERE / "energy.json").read_text()),
           "panama": json.loads((HERE / "reference.json").read_text())["archive"]}
OUT = HERE.parents[1] / "reports" / "identity"


def data(case, path):
    for file, expected in LOCKS.items():
        if sha256((HERE.parent / file).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen reader or scorer changed")
    source = SOURCES[case]
    records, labels = energy(path, source["raw"])
    if (checksum(records), checksum(labels)) != (source["records"], source["labels"]):
        raise ValueError("unexpected text or editorial reference")
    return records, labels


def run(case, path):
    records, gold = data(case, path)
    early = [r for r in records if int(r["id"][1:]) <= 48]
    removed = [r["id"] for r in records if int(r["id"][1:]) > 48]
    original = analyze(records)
    reduced = analyze(records, withdraw=removed)
    if reduced != analyze(early):
        raise ValueError("withdrawal changed retained-only result")
    if original != analyze(records[::-1]):
        raise ValueError("restoring records in reverse order changed the result")
    entries = original["mentions"]
    results = arms(gold, entries, original["dates"])
    decisions = original["decisions"]
    transitions = Counter()
    for k, decision in reduced["decisions"].items():
        if k in decisions and decisions[k]["key"] != decision["key"]:
            transitions[decision["basis"] + " to " + decisions[k]["basis"]] += 1
    scores = results["scores"]
    results.update(
        case=case, held_out=case in NEW, inputs=SOURCES[case], code=LOCKS,
        dated=sum(bool(v) for v in original["dates"].values()),
        output_sha256=checksum(original), withdrawn_sha256=checksum(reduced),
        changed_keys=dict(transitions), withdrawal_verified=True, restoration_verified=True,
        decisions=dict(Counter(v["basis"] for v in decisions.values())),
        improvement=(scores["combined"]["macro_f1"] > scores["previous"]["macro_f1"] and
                     results["versus_previous"]["macro_gain_excluding_largest"] > 0),
        beats_detection=scores["combined"]["macro_f1"] > scores["detection"]["macro_f1"])
    return results


def serialize(result):
    # Keep each individual's full recount on a single line.
    people = result["people"]
    header = json.dumps({k: v for k, v in result.items() if k != "people"}, indent=2)
    rows = [f"    {json.dumps(p)}: {json.dumps(values)}" for p, values in people.items()]
    return header[:-2] + ',\n  "people": {\n' + ",\n".join(rows) + "\n  }\n}\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=SOURCES)
    p.add_argument("volume", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    report = run(args.case, args.volume)
    if args.check:
        if json.loads((OUT / (args.case + ".json")).read_text()) != report:
            raise ValueError("identity results changed")
        print(f"Verified {args.case} including withdrawals and per-person scores.")
    else:
        print(serialize(report), end="")
