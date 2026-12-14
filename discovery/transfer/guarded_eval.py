"""Retrospective grouping comparison on the locked diplomatic packets."""

import argparse
import json
from pathlib import Path

from .. import guarded, identity
from .identity_eval import OUT, SOURCES, checksum, data
from .naming import grouping


def run(case, path):
    records, gold = data(case, path)
    old = identity.analyze(records)
    saved = json.loads((OUT / (case + ".json")).read_text())
    if checksum(old) != saved["output_sha256"]:
        raise ValueError("frozen comparison changed")
    current = guarded.analyze(records)
    return {
        "case": case,
        "prior": grouping(gold, old)["scores"],
        "guarded": grouping(gold, current)["scores"],
        "guarded_sha256": checksum(current),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=SOURCES)
    parser.add_argument("volume", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.case, args.volume), indent=2))
