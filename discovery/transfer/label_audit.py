"""Post hoc sensitivity to multiword spellings with competing reference IDs."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from ..identity import analyze
from .identity_eval import OUT, SOURCES, checksum, data
from .individual import arms


def collisions(records, gold):
    by_form = defaultdict(lambda: defaultdict(list))
    for r in records:
        source = r["id"]
        for p in gold[source]:
            a, b = p["span"]
            form = " ".join(r["text"][a:b].casefold().split())
            if " " in form and p["person"]:
                by_form[form][p["person"]].append([source, a, b])
    return {k: dict(v) for k, v in by_form.items() if len(v) > 1}


def audit(case, path):
    records, gold = data(case, path)
    conflicts = collisions(records, gold)
    if not conflicts:
        return {"collisions": {}}
    excluded = {person for group in conflicts.values() for person in group}
    subset = {k: [row for row in rows if row["person"] not in excluded] for k, rows in gold.items()}
    original = analyze(records)
    if checksum(original) != json.loads((OUT / (case + ".json")).read_text())["output_sha256"]:
        raise ValueError("predictions changed")
    result = arms(subset, original["mentions"], original["dates"])
    return {"collisions": conflicts, "excluded_from_scoring": sorted(excluded),
            "scores": result["scores"], "versus_previous": result["versus_previous"],
            "versus_detection": result["versus_detection"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing VOLUME.xml by case key")
    args = parser.parse_args()
    print(json.dumps({k: audit(k, args.directory / f"{k}.xml") for k in SOURCES}, indent=2))
