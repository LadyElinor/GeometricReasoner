"""Print related passages for inspection, preserving all equivalence exclusions."""

import argparse
import json
from pathlib import Path

from ..similarity.geometry import vectors
from .rank import ARMS, rank, review, snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--retain", nargs="+", help="only documents available at this snapshot")
    p.add_argument("--withdraw", nargs="+", default=[])
    p.add_argument("--method", choices=ARMS, default="structured")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    graph, texts = snapshot(json.loads(args.packet.read_text()), args.retain, args.withdraw)
    receipt, scores = rank(graph, texts, vectors("lg"), args.seed)
    print(json.dumps({**receipt, "method": args.method, "review_only": True,
                      "pairs": review(graph, texts, scores, args.method, args.limit)}, indent=2))


if __name__ == "__main__":
    main()
