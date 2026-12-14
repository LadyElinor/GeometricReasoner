"""Evaluate the saved targets after extraction, allowing multiple role spans."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from ..context import construct
from ..induce import digest, key
from .evaluate import GOLD, HERE, PLAN, REPORT, alignment, covers, score, validate

OUTPUT = REPORT.with_name("nixon-context.json")


def measure(graph, texts):
    # Legacy alignment checks polarity, adjuncts, dates, modals and dependencies.
    # Ignore its status field, since legacy keys omit proposition context.
    view = {**graph, "findings": {key(e): {"status": None} for e in graph["events"]}}
    aligned, rows = alignment(view, texts)
    targets = {k: spec for k, spec in GOLD.items() if spec["source"] in texts}
    slots, complete, extra = {}, set(), {}
    for name, spec in targets.items():
        event = rows.get(aligned[name].get("event"))
        if event is None:
            continue
        missing = set(aligned[name]["missing"])
        for role in ("actor", "object"):
            if spec[role] is None:
                continue
            candidates = [m for m in event["mentions"] if m["role"] == role and covers(m, spec[role])]
            if len(candidates) == 1:
                m = candidates[0]
                slots[f"{name}.{role}"] = m
                if role in missing:
                    extra[name] = m
                    missing.remove(role)
        if not missing:
            complete.add(name)
    links = {}
    for label, pair in PLAN["links"].items():
        names = [slot.split(".")[0] for slot in pair]
        if set(names) <= targets.keys():
            a, b = (slots.get(k) for k in pair)
            links[label] = bool(set(names) <= complete and a and b and a["group"] == b["group"])
    coverage = {k: any(set(path) <= complete for path in paths)
                for k, paths in PLAN["questions"].items() if any(set(p) <= targets.keys() for p in paths)}
    direct = score(view, texts)
    return {"eligible": len(targets), "complete": len(complete), "links": links,
            "single_role": {"complete": direct["exact"], "links": sum(direct["links"].values()),
                            "coverage": list(direct["witness_coverage"].values()).count("covered")},
            "coverage": coverage}, extra, slots


def evaluate(records):
    manifest = json.loads((HERE / "sources.json").read_text())
    if [(r["id"], r["origin"], digest(r["text"])) for r in records] != [
            (s["id"], s["origin"], s["sha256"]) for s in manifest]:
        raise ValueError("wrong packet")
    report = {"source_hashes": {s["id"]: s["sha256"] for s in manifest}, "phases": {}}
    for name, group in PLAN["phases"].items():
        docs = [r for r in records if r["id"] in group]
        graph = construct(docs)
        validate(graph, docs)
        phase, extra, slots = measure(graph, {r["id"]: r["text"] for r in docs})
        phase["conflicts"] = [f["paths"] for f in graph["findings"].values() if f["status"] == "Conflict"]
        phase["modal_status"] = {k: x["status"] for k, x in graph["paths"].items()}
        report["phases"][name] = phase
        if name == "full":
            report["additional_mentions"] = extra
            report["summary"] = {"events": len(graph["events"]), "propositions": len(graph["findings"]),
                                 "repeated_groups": len(graph["participants"]), "bindings": len(graph["aliases"])}
            report["link_endpoints"] = {k: slots.get(k) for pair in PLAN["links"].values() for k in pair}
            rows = {e["id"]: e for e in graph["events"]}
            groups = defaultdict(list)
            for e in rows.values():
                groups[e["proposition"]["id"]].append(e)
            report["cross_document"] = [
                [{"id": e["id"], "span": e["span"], "embedded": e["embedded"],
                  "status": graph["findings"][e["proposition"]["id"]]["status"]} for e in group]
                for group in groups.values() if len({e["source"] for e in group}) > 1]
            previous = json.loads((REPORT.parent / "nixon-trace.jsonl").read_text().splitlines()[0])
            report["prior_alerts"] = []
            for alert in previous["conflicts"]:
                pair = [rows[alert["paths"][sign][0]] for sign in ("+", "-")]
                report["prior_alerts"].append({
                    "same_proposition": pair[0]["proposition"]["id"] == pair[1]["proposition"]["id"],
                    "spans": {e["id"]: {"sentence": e["span"], "parts": e["proposition"]["parts"]}
                              for e in pair}})
    return report


if __name__ == "__main__":
    result = evaluate(json.loads(Path(sys.argv[1]).read_text()))
    if "--check" in sys.argv:
        if result != json.loads(OUTPUT.read_text()):
            raise ValueError("context report differs")
        print("Verified contextual identity on all seven evidence sets.")
    else:
        print(json.dumps(result, indent=2))
