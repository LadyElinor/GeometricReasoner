"""Answer a single question or process a JSONL stream of independent requests."""

import argparse
import json
import sys
from pathlib import Path

from .logic import solve
from .model import default_model, load
from .semantic import semantic
from .spatial import locate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, help="alternative validated weights")
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("review-evidence", help="inspect a decision packet").add_argument("packet")
    ask = sub.add_parser("ask", help="controlled English")
    ask.add_argument("prompt")
    ask.add_argument("--policy", choices=["open", "minibench"], default="open")
    ask.add_argument(
        "--investigate", action="store_true", help="try deleting each premise"
    )
    records = sub.add_parser("semantic", help="reason over a typed evidence packet")
    records.add_argument("file", type=Path)
    records.add_argument("--omit-role", action="append", default=[])
    records.add_argument("--omit-source", action="append", default=[])
    space = sub.add_parser("locate", help="solve a JSON position problem")
    space.add_argument("file", type=Path)
    sub.add_parser(
        "batch", help="read one independent text or spatial task per line on stdin"
    )
    args = parser.parse_args()
    try:
        if args.mode == "review-evidence":
            from .decision_review import read_review
            print(json.dumps(read_review(args.packet), indent=2, sort_keys=True))
            return 0
        model = load(args.checkpoint) if args.checkpoint else default_model()
        if args.mode == "ask":
            result = solve(
                args.prompt,
                policy=args.policy,
                investigate=args.investigate,
                model=model,
            )
        elif args.mode == "semantic":
            result = semantic(
                json.loads(args.file.read_text(encoding="utf-8")),
                omit_roles=args.omit_role,
                omit_sources=args.omit_source,
                model=model,
            )
        elif args.mode == "locate":
            result = locate(
                json.loads(args.file.read_text(encoding="utf-8")), model=model
            )
        else:
            errors = 0
            for line in sys.stdin:
                try:
                    task = json.loads(line)
                    if isinstance(task, dict) and "prompt" in task:
                        if (
                            not set(task) <= {"prompt", "policy", "investigate"}
                            or type(task.get("investigate", False)) is not bool
                        ):
                            raise ValueError(
                                "unexpected fields or invalid investigate option"
                            )
                        response = solve(**task, model=model)
                    else:
                        response = locate(task, model=model)
                except ValueError as exc:
                    errors += 1
                    response = {"answer": "Unsupported", "error": str(exc)}
                print(json.dumps(response), flush=True)
            return 2 if errors else 0
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
