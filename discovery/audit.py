"""Post-run triage. Never changes scores or promotes a mention to an outcome."""
from collections import Counter

from .induce import key


def concerns(event):
    flags = []
    if not event["actor"] or not event["object"]:
        flags.append("missing core argument")
    if event["embedded"] or event["modals"] or event["requires"] or event["condition"]:
        flags.append("qualified context")
    arguments = [event["actor"], event["object"], *[p["target"] for p in event["adjuncts"]]]
    if any(a and a["shape"] == "PRON" for a in arguments):
        flags.append("unresolved reference")
    if any(a and a["canonical"] != a["name"] for a in arguments):
        flags.append("unverified alias")
    return flags


def audit(graph):
    events = {e["id"]: e for e in graph["events"]}
    conflicts = []
    for finding in graph["findings"].values():
        if finding["status"] != "Conflict":
            continue
        flags = {flag for chain in finding["paths"].values() for i in chain
                 for flag in concerns(events[i])}
        conflicts.append({"paths": finding["paths"], "flags": sorted(flags),
                          "action": "withhold" if flags else "review both propositions"})
    return {"conflicts": conflicts, "flags": dict(Counter(
        issue for event in events.values() for issue in concerns(event)))}


def projected(graph, ids):
    """Emit a compact trace for requested events without copying source sentences."""
    for e in graph["events"]:
        if e["id"] not in ids:
            continue
        row = {"id": e["id"], "span": e["span"], "predicate": e["predicate"],
               "positive": e["positive"], "modals": e["modals"], "requires": e["requires"],
               "times": [[t["kind"], t["date"], t["span"]] for t in e["times"]],
               "status": graph["findings"][key(e)]["status"], "flags": concerns(e)}
        for name in ("actor", "object"):
            arg = e[name]
            if arg:
                row[name] = [arg["span"], arg["canonical"]]
        yield row
