"""Print human-review suggestions for a raw discovery packet. Never edit the graph."""

import argparse
import json
from pathlib import Path

import numpy as np

from ..context import construct
from .geometry import vectors
from .reader import blocked_examples, retrieve


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--vectors", choices=("md", "lg"), required=True)
    p.add_argument("--show-blocked", action="store_true",
                   help="also show up to three vetoed comparisons for auditing")
    args = p.parse_args()
    graph = construct(json.loads(args.packet.read_text()))
    # Neither trained update cleared validation. No training labels at runtime.
    report = retrieve(graph, vectors(args.vectors), np.zeros(302))
    if args.show_blocked:
        report["blocked_examples"] = blocked_examples(graph, vectors(args.vectors))
    print(json.dumps({"vectors": args.vectors, "method": "cosine", **report}, indent=2))


if __name__ == "__main__":
    main()
