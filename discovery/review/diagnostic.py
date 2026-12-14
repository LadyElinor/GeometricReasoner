"""Post hoc check of the explicit-role priority using the saved pilot scores."""

import json

from .benchmark import HERE, REPORT, tally


def recount(report, decisions):
    keys = json.loads((HERE / "pairs.json").read_text())
    result = {}
    for method in ("predicate", "row", "context"):
        by_case = {}
        for case, data in report["cases"].items():
            labels = data["labeled"]
            # Sorted pair IDs, rather than the shuffled worksheet IDs, break ties.
            eligible = [k for k, v in labels.items() if v is not None]
            ids = sorted(eligible, key=lambda k: (not labels[k]["explicit"], -labels[k][method],
                                                 sorted(keys[k][1:])))[:5]
            if method == "context" and ids != data["inspected"]["structured"]:
                raise ValueError("priority rule did not reproduce")
            by_case[case] = ids
        result[method] = {"inspected": by_case,
                          "total": tally([k for ids in by_case.values() for k in ids], decisions)}
    return result


if __name__ == "__main__":
    saved = json.loads(REPORT.read_text())
    print(json.dumps({j: recount(saved, json.loads((HERE / j).read_text()))
                      for j in saved["reviews"]}, indent=2))
