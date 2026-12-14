"""Score identity assignments separately from cross-document grouping."""

from collections import Counter, defaultdict
from statistics import mean

from ..attribution import reference
from .individual import outcomes, summary


def naming(gold, decisions, accepted):
    """Score every labeled occurrence, including missed and singleton people.

    accepted maps reference IDs to independently supplied, normalized full-name
    keys. Reject aliases shared by different IDs instead of rewarding homonyms.
    """
    owners = {}
    for person, names in accepted.items():
        if not names or isinstance(names, str):
            raise ValueError("supply one or more accepted names per person")
        for name in names:
            if (
                not name.startswith("name:")
                or len(name.removeprefix("name:").split()) < 2
            ):
                raise ValueError("full name keys required")
            if owners.setdefault(name, person) != person:
                raise ValueError("ambiguous reference name")
    people = defaultdict(Counter)
    seen = set()
    for source, rows in gold.items():
        for row in rows:
            person = row["person"]
            ref = reference(source, row["span"])
            if ref in seen or person not in accepted:
                raise ValueError("duplicate span or unknown person")
            seen.add(ref)
            key = decisions.get(ref, {}).get("key")
            if ref not in decisions:
                status = "missed"
            elif not key or key.startswith("spelling:"):
                status = "unresolved"
            elif owners.get(key) == person:
                status = "correct"
            else:
                status = "wrong"
            people[person][status] += 1
    if not people:
        raise ValueError("no reference mentions")
    statuses = ("correct", "wrong", "unresolved", "missed")
    return {
        "people": {k: dict(v) for k, v in people.items()},
        "totals": {s: sum(p[s] for p in people.values()) for s in statuses},
        "macro": {s: mean(p[s] / p.total() for p in people.values()) for s in statuses},
    }


def grouping(gold, result):
    decisions = result["decisions"]
    keys = {k: d["key"] for k, d in decisions.items()}
    rows, wrong = outcomes(gold, keys, result["mentions"], decisions)
    return {"scores": summary(rows, wrong), "people": rows}
