"""Read only after induction. The offsets below are test labels, never features."""
import json
import sys
from collections import Counter
from pathlib import Path

from ..induce import digest, induce, key, reopen

HERE = Path(__file__).parent
GOLD = json.loads((HERE / "anchors.json").read_text())
PLAN = json.loads((HERE / "paths.json").read_text())
REPORT = HERE.parents[1] / "reports" / "nixon.json"


def covers(phrase, offset):
    return phrase is not None and phrase["span"][0] <= offset < phrase["span"][1]


def alignment(graph, texts):
    by_id = {e["id"]: e for e in graph["events"]}
    aligned = {}
    for label, spec in GOLD.items():
        event = by_id.get(f'{spec["source"]}:{spec["verb"]}')
        if not event:
            aligned[label] = {"missing": ["predicate"]}
            continue
        missing = [role for role in ("actor", "object")
                   if spec[role] is not None and not covers(event[role], spec[role])]
        if "via" in spec:
            # Adjuncts were frozen as literal head tokens following their predicate.
            offset = texts[spec["source"]].index(spec["via"], spec["verb"])
            if not any(covers(a["target"], offset) for a in event["adjuncts"]):
                missing.append("adjunct")
        if event["positive"] == spec.get("negative", False):
            missing.append("sign")
        if event["modals"] != ([spec["modal"]] if "modal" in spec else []):
            missing.append("modal")
        for field in ("date", "deadline"):
            if field in spec and not any(d["date"] == spec[field] and
                    (field != "deadline" or d["kind"] == "deadline") for d in event["times"]):
                missing.append(field)
        if "requires" in spec:
            cause = GOLD[spec["requires"]]
            if f'{cause["source"]}:{cause["verb"]}' not in event["requires"]:
                missing.append("condition")
        aligned[label] = {"missing": missing, "event": event["id"], "predicate": event["predicate"],
                          "status": graph["findings"][key(event)]["status"]}
    return aligned, by_id


def score(graph, texts):
    aligned, events = alignment(graph, texts)
    documents = set(graph["sources"])
    present = {k for k, spec in GOLD.items() if spec["source"] in documents}
    exact = {k for k in present if not aligned[k]["missing"]}

    def linked(pair):
        entities = []
        for slot in pair:
            k, role = slot.split(".")
            if k not in exact:
                return False
            entities.append(events[aligned[k]["event"]][role]["canonical"])
        return entities[0] == entities[1]

    links = {name: linked(pair) for name, pair in PLAN["links"].items()
             if all(slot.split(".")[0] in present for slot in pair)}
    questions = {}
    for name, alternatives in PLAN["questions"].items():
        expected = any(set(path) <= present for path in alternatives)
        recovered = any(set(path) <= exact for path in alternatives)
        questions[name] = "absent" if not expected else "covered" if recovered else "missed"
    return {"anchors": len(present), "located": sum("event" in aligned[k] for k in present),
            "exact": len(exact), "links": links, "witness_coverage": questions}


def validate(graph, records):
    texts = {r["id"]: r["text"] for r in records}
    if graph["sources"] != {k: digest(v) for k, v in texts.items()}:
        raise ValueError("source mismatch")
    ids = set()
    for e in graph["events"]:
        text = texts[e["source"]]
        a, b = e["span"]
        if (not 0 <= a < b <= len(text) or digest(text[a:b].casefold()) != e["passage"]
                or not a <= e["verb"][0] < e["verb"][1] <= b):
            raise ValueError(f"broken event: {e['id']}")
        for item in [e["actor"], e["object"], *e["times"], *[p["target"] for p in e["adjuncts"]]]:
            if item and not a <= item["span"][0] < item["span"][1] <= b:
                raise ValueError("unanchored argument")
        ids.add(e["id"])
    for alias in graph["aliases"].values():
        if not alias["spans"] or not all(0 <= a < b <= len(texts[src]) for src, a, b in alias["spans"]):
            raise ValueError("unanchored alias")
    for e in graph["events"]:
        if not set(e["requires"]) - {None} <= ids:
            raise ValueError("unanchored premise")
    for kind in graph["schema"].values():
        if not kind["instances"] or not set(kind["instances"]) <= ids:
            raise ValueError("unanchored pattern")
    for result in graph["findings"].values():
        if not all(path and set(path) <= ids for path in result["paths"].values()):
            raise ValueError("unanchored conclusion")


def evaluate(records):
    manifest = json.loads((HERE / "sources.json").read_text())
    if [(r["id"], r["origin"], digest(r["text"])) for r in records] != [
            (s["id"], s["origin"], s["sha256"]) for s in manifest]:
        raise ValueError("wrong packet")
    report = {"phases": {}, "source_hashes": {s["id"]: s["sha256"] for s in manifest}}
    previous = None
    for name, group in PLAN["phases"].items():
        docs = [r for r in records if r["id"] in group]
        graph = induce(docs)
        validate(graph, docs)
        texts = {r["id"]: r["text"] for r in docs}
        phase = score(graph, texts)
        report["phases"][name] = phase
        if previous is not None and not name.startswith("without"):
            updates = reopen(previous, graph)
            phase["new_conflicts"] = [v for v in updates.values() if v["to"] == "Conflict"]
        previous = graph
        if name == "full":
            report["alignment"] = alignment(graph, texts)[0]
            report["summary"] = {
                "events": len(graph["events"]), "patterns": len(graph["schema"]),
                "recurrent": sum(t["recurrent"] for t in graph["schema"].values()),
                "alias_candidates": len(graph["aliases"]),
                "findings": dict(Counter(f["status"] for f in graph["findings"].values())),
                "complete_time_fits": sum(e["window"]["fits"] is not None for e in graph["events"]),
                "actual_condition_links": sum(sum(p is not None for p in e["requires"]) for e in graph["events"]),
            }
    return report


if __name__ == "__main__":
    result = evaluate(json.loads(Path(sys.argv[1]).read_text()))
    if "--check" in sys.argv:
        if result != json.loads(REPORT.read_text()):
            raise ValueError("discovery report differs")
        print("Verified six sources, event spans and all seven evidence sets.")
    else:
        print(json.dumps(result, indent=2))
