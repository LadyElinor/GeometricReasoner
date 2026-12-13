"""Post-exposure measurement. Only the scorer knows the case or query labels."""
import json
import sys
from pathlib import Path

from ..conditional import construct
from ..induce import digest
from .evaluate import GOLD, HERE, PLAN, REPORT, alignment, score, validate

OUTPUT = REPORT.with_name("nixon-conditional.json")


def evaluate(records):
    manifest = json.loads((HERE / "sources.json").read_text())
    if [(r["id"], r["origin"], digest(r["text"])) for r in records] != [
            (s["id"], s["origin"], s["sha256"]) for s in manifest]:
        raise ValueError("wrong packet")
    result = {"source_hashes": {s["id"]: s["sha256"] for s in manifest}, "phases": {}}
    for name, group in PLAN["phases"].items():
        docs = [r for r in records if r["id"] in group]
        graph = construct(docs)
        validate(graph, docs)
        texts = {r["id"]: r["text"] for r in docs}
        phase = score(graph, texts)
        aligned, rows = alignment(graph, texts)
        available = {k: spec for k, spec in GOLD.items() if spec["source"] in texts}
        for field, label in (("requires", "dependencies"), ("deadline", "deadlines")):
            matches = {}
            for k, spec in available.items():
                if field not in spec:
                    continue
                item = rows.get(aligned[k].get("event"))
                if field == "requires":
                    parent = aligned[spec[field]].get("event")
                    matches[k] = bool(parent and item and parent in item["requires"])
                else:
                    matches[k] = bool(item and any(b["date"] == spec[field] for b in item["cutoffs"]))
            phase[label] = matches
        result["phases"][name] = phase
        if name == "full":
            result["repairs"] = graph["repairs"]
            result["targets"] = {k: rows[aligned[k]["event"]] for k, spec in available.items()
                                 if ("requires" in spec or "deadline" in spec or
                                     any(x.get("requires") == k for x in available.values()))
                                 and "event" in aligned[k]}
            result["modal_paths"] = graph["paths"]
            result["modal_evidence"] = {
                k: {field: rows[k][field] for field in ("source", "verb", "span", "guards")}
                for k in graph["paths"]
            }
            baseline = json.loads(REPORT.read_text())["alignment"]
            result["alignment_changes"] = {k: {"before": baseline[k], "after": a}
                                           for k, a in aligned.items() if baseline[k] != a}
    return result


if __name__ == "__main__":
    report = evaluate(json.loads(Path(sys.argv[1]).read_text()))
    if "--check" in sys.argv:
        if report != json.loads(OUTPUT.read_text()):
            raise ValueError("conditional report differs")
        print("Verified conditional paths on all seven evidence sets.")
    else:
        print(json.dumps(report, indent=2))
