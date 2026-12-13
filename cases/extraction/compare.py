"""Join extracted observations to both references only after extraction."""
import json
import sys
from pathlib import Path

from cases.challenger import RECORDS, RULES, assess, vocabulary

from .read import digest

snapshot = Path(__file__).with_name("reference-3f8171e.json").read_bytes()
if digest(snapshot) != "4f68ac9a0a173d81f8f9ce8c063fd81e61c93de43375dbbe3c0eb6d24e7abfe3":
    raise ValueError("original benchmark changed")
ORIGINAL = json.loads(snapshot)["records"]
LEGACY = RULES[:-1] + [("four_manager_poll", "continuing_dissent", "four_manager_poll_with_dissent")]
FIELDS = ("boundary_F", "estimate_F", "plus_minus_F", "call", "meeting", "liftoff")


def graph(hits):
    records = {}
    for hit in hits:
        record = records.setdefault(hit["record"], {"facts": []})
        key, value = hit["key"], hit["value"]
        if key in FIELDS:
            if key in record and record[key] != value:
                raise ValueError(f"inconsistent values for {key}")
            record[key] = value
        elif value is True:
            record["facts"].append(key)
        else:
            raise ValueError(f"bad fact {key}")
    return records


def edges(records):
    return {(name, fact) for name, r in records.items() for fact in r["facts"]}


def values(records):
    return {(name, field, r[field]) for name, r in records.items() for field in FIELDS if field in r}


def score(expected, actual):
    tp = len(expected & actual)
    return {"matched": tp, "expected": len(expected), "predicted": len(actual),
            "precision": tp / len(actual) if actual else None,
            "recall": tp / len(expected) if expected else None,
            "missed": sorted(expected - actual), "extra": sorted(actual - expected)}


def compare(actual, reference=RECORDS, rules=RULES):
    queries = vocabulary(reference, rules)
    result = {"signed_edges": score(edges(reference), edges(actual)),
              "values": score(values(reference), values(actual))}
    for label, select in [
        ("full", lambda r: True),
        ("before_notes", lambda r: r["packet"] < 5),
        ("without_review", lambda r: r["family"] != "review"),
        ("without_packet_four", lambda r: r["packet"] != 4),
        ("institutional", lambda r: r["packet"] <= 3),
    ]:
        # Only group membership comes from the reference during withdrawals.
        ids = {name for name, r in reference.items() if select(r)}

        def evaluate(data, ids=ids):
            run = assess({k: v for k, v in data.items() if k in ids}, rules=rules, queries=queries)
            return {k: [v["answer"], v["status"]] for k, v in run["findings"].items()}, run

        expected, gold = evaluate(reference)
        predicted, run = evaluate(actual)
        diff = {k: [expected[k], predicted[k]] for k in queries if expected[k] != predicted[k]}
        result[label] = {"matched": len(queries) - len(diff), "total": len(queries),
                         "differences": diff, "timing": run["timing"],
                         "timing_matches": run["timing"] == gold["timing"],
                         "residual": run["residual"],
                         "residual_matches": run["residual"] == gold["residual"]}
    return result


def report(hits):
    records = graph(hits)
    direct = graph([h for h in hits if not h["interpretation"]])
    return {"original": compare(records, ORIGINAL, LEGACY),
            "corrected": compare(records),
            "without_interpretations": compare(direct)}


if __name__ == "__main__":
    print(json.dumps(report(json.loads(Path(sys.argv[1]).read_text())["hits"]), indent=2))
