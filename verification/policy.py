"""Post hoc sensitivity to the readout policy for the frozen MiniBench archive."""

import argparse
import json
from collections import Counter
from pathlib import Path

from bench.evaluate import frozen_cases, inference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    path = parser.parse_args().archive
    report = {}
    for row in frozen_cases(path):
        for mode in ("open", "minibench"):
            answers = [inference(p, mode) for p in row["prompts"]]
            counts = Counter(
                pairs=1,
                strict=int(answers == row["expected"]),
                correct=sum(
                    p == e for p, e in zip(answers, row["expected"], strict=True)
                ),
                determinate_errors=sum(
                    p in ("True", "False") and p != e
                    for p, e in zip(answers, row["expected"], strict=True)
                ),
                unknown=answers.count("Unknown"),
                conflict=answers.count("Conflict"),
                unsupported=answers.count("Unsupported"),
            )
            by_kind = report.setdefault(mode, {})
            for group in ("total", row["condition"]):
                by_kind.setdefault(group, Counter()).update(counts)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
