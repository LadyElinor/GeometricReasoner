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
    p.add_argument("--case-dir", type=Path, help="optional local SAP CASE checkpoint")
    p.add_argument("--header-only", action="store_true", help="disable context rows for SAP CASE")
    p.add_argument("--attribution", action="store_true", help="include source-bound people and speech")
    args = p.parse_args()
    if args.header_only and not args.case_dir:
        p.error("--header-only requires --case-dir")
    if args.case_dir and (not args.case_dir.is_dir() or args.method not in ("structured", "context")):
        p.error("SAP CASE requires a local directory and --method structured or context")
    graph, texts = snapshot(json.loads(args.packet.read_text()), args.retain, args.withdraw)
    if args.case_dir:
        from .sap import rank_case
        receipt, scores = rank_case(graph, texts, args.case_dir, args.seed, not args.header_only)
    else:
        receipt, scores = rank(graph, texts, vectors("lg"), args.seed)
        receipt["backend"] = "en_core_web_lg 3.8.0"
    pairs = review(graph, texts, scores, args.method, args.limit)
    if args.attribution:
        from ..attribution import annotate, explain
        people = annotate([{"id": k, "origin": graph["origins"][k], "text": v}
                           for k, v in texts.items()])
        for pair in pairs:
            for side in ("left", "right"):
                pair[side]["attribution"] = explain(people, pair[side])
    print(json.dumps({**receipt, "method": args.method, "review_only": True,
                      "pairs": pairs}, indent=2))


if __name__ == "__main__":
    main()
