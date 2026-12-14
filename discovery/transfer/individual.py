"""Equal weight for every tagged person with a cross-document reference pair."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations

from ..attribution import reference
from ..identity import SIGNALS, comparison, decide


def outcomes(gold, keys, entries=None, links=None):
    """Compare exact spans. A false link affects both people's individual scores."""
    counts = defaultdict(Counter)
    groups = defaultdict(list)
    spellings = defaultdict(list)
    for doc, rows in gold.items():
        for row in rows:
            person = row["person"]
            if person:
                counts[person][doc] += 1
                key = reference(doc, row["span"])
                if keys.get(key):
                    groups[keys[key]].append((doc, person, key))
                    if links is not None:
                        spellings[entries[key]["surface"]].append((doc, person, key))
    people = {}
    for person, docs in sorted(counts.items()):
        total = (sum(docs.values()) ** 2 - sum(n*n for n in docs.values())) // 2
        people[person] = {"gold": total, "correct": 0, "wrong": 0}
    wrong = 0
    for buckets in (groups, spellings):
        for group in buckets.values():
            for (left, p, a), (right, q, b) in combinations(group, 2):
                if left == right:
                    continue
                if buckets is spellings and (keys[a] == keys[b] or not comparison(entries, links, a, b)):
                    continue
                if p == q:
                    people[p]["correct"] += 1
                else:
                    people[p]["wrong"] += 1
                    people[q]["wrong"] += 1
                    wrong += 1
    return people, wrong


def f1(v):
    return Fraction(2*v["correct"], v["gold"] + v["correct"] + v["wrong"])


def summary(people, wrong):
    eligible = [p for p in people.values() if p["gold"]]
    if not eligible:
        raise ValueError("no identities with cross-document pairs")
    gold = sum(v["gold"] for v in eligible)
    hits = sum(v["correct"] for v in eligible)
    return {"eligible": len(eligible), "gold": gold, "correct": hits, "wrong": wrong,
            "wrong_singleton_ends": sum(v["wrong"] for v in people.values() if not v["gold"]),
            "macro_f1": round(float(sum(map(f1, eligible)) / len(eligible)), 8),
            "macro_recall": round(sum(v["correct"]/v["gold"] for v in eligible)/len(eligible), 8),
            "pair_f1": round(2*hits / (gold+hits+wrong), 8)}


def delta(base, trial):
    differences = {k: f1(trial[k]) - f1(v) for k, v in base.items() if v["gold"]}
    largest = max(differences, key=differences.get)
    n = len(differences)
    return {"higher": sum(v > 0 for v in differences.values()),
            "lower": sum(v < 0 for v in differences.values()),
            "unchanged": sum(v == 0 for v in differences.values()),
            "largest_gain": largest,
            "macro_gain_excluding_largest": round(float((sum(differences.values()) -
                                                        differences[largest]) / (n-1)), 8) if n > 1 else None}


def arms(gold, entries, dates):
    details, scores = {}, {}

    def evaluate(method, keys, links=None):
        rows, errors = outcomes(gold, keys, entries, links)
        scores[method] = summary(rows, errors)
        if method in ("previous", "detection", "context", "combined"):
            details[method] = rows

    original = {k: x["baseline"] for k, x in entries.items() if "repeated_from" not in x}
    evaluate("previous", original)
    evaluate("detection", {k: x["baseline"] for k, x in entries.items()})
    links = decide(entries, dates)
    evaluate("context", {k: v["key"] for k, v in links.items() if k in original}, links)
    evaluate("combined", {k: v["key"] for k, v in links.items()}, links)
    evaluate("without_spelling", {k: v["key"] for k, v in links.items()
                                  if v["key"] and v["key"].startswith("name:")})
    evaluate("without_fallback", {k: v["key"] for k, v in links.items()})
    for cue in SIGNALS:
        subset = decide(entries, dates, set(SIGNALS) - {cue})
        evaluate("without_" + cue, {k: v["key"] for k, v in subset.items()}, subset)
    for people in details.values():
        for row in people.values():
            row["f1"] = round(float(f1(row)), 8) if row["gold"] else None
    return {"scores": scores, "versus_previous": delta(details["previous"], details["combined"]),
            "versus_detection": delta(details["detection"], details["combined"]),
            "people": {key: {m: rows[key] for m, rows in details.items()}
                       for key in details["previous"]}}
