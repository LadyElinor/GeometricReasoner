"""Reproducible evaluation. The predictor only receives an individual prompt."""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from geometric_reasoner import default_model, locate, solve

from .fresh import geometry_cases, logic_cases

COMMITMENT = "25e4051d72cba5270ce35416b7c606902aebcbfe01c2282c62461b856e80308d"
MINIBENCH = "ac390874bf76eda7c0c8c6d16e87d2954ac51eabce885818e59e46412bdec7b4"
REGRESSION = "eaeca8c65f41d86115719d31302fe22616636d581b1a8a1d9208b17886847cb1"
PHASE4B = "07ec2e4489b3bfdfaf5aa19e5b39221908ae73eae186ea2b7148fb35c78ce843"


def shortcut(prompt):
    """The earlier surface rival. No chain traversal or access to the other side."""
    premises, q = prompt.rstrip(".").split("True or false: ")
    if " than " in q:
        person, _, rel, _, _ = q.split()
        match = re.search(rf"\b{person} is an? (\w+)\.", premises)
        if match is None:
            return "Unsupported"
        return str(
            bool(
                re.search(
                    rf"\b{match[1]}(?:s|es) are {rel} than ", premises, re.IGNORECASE
                )
            )
        )
    hits = [
        s for s in premises.strip(". ").split(". ") if s.split()[-1] == q.split()[-1]
    ]
    if not hits:
        return "Unsupported"
    clause = next((s for s in hits if " both " in s), hits[0])
    return str((" not " in q) == (" not " in clause))


def read_jsonl(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("input digest does not match the protocol")
    return [json.loads(line) for line in data.splitlines()]


def known_cases():
    return read_jsonl(Path(__file__).with_name("regression.jsonl"), REGRESSION)


def frozen_cases(path):
    rows = read_jsonl(path, MINIBENCH)
    for r in rows:
        sides = r["original"], r["perturbed"]
        yield {
            "condition": r["family"],
            "index": r["pair_id"],
            "prompts": [s["prompt"] for s in sides],
            "expected": [s["answer"] for s in sides],
        }


def case_digest(rows):
    return sha256(
        json.dumps(rows, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()


def inference(prompt, policy):
    try:
        return solve(prompt, policy=policy)["answer"]
    except ValueError:
        return "Unsupported"


def score(rows, policy="open"):
    totals, by_condition, outcomes = Counter(), {}, []
    for r in rows:
        p, q = r["prompts"]
        responses = {
            "graph": [inference(p, policy), inference(q, policy)],
            "shortcut": [shortcut(p), shortcut(q)],
        }
        if "phase4b" in r:
            responses["phase4b"] = r["phase4b"]
        expected = r["expected"]
        if len(expected) != 2 or not set(expected) <= {"True", "False"}:
            raise ValueError("paired scoring requires two determinate labels")
        counts = Counter(pairs=1, holds=int(expected[0] == expected[1]))
        for name, preds in responses.items():
            counts[name] = int(preds == expected)
            counts[name + "_correct_answers"] = sum(
                x == y for x, y in zip(preds, expected, strict=True)
            )
            counts[name + "_abstentions"] = sum(
                x not in ("True", "False") for x in preds
            )
        if "phase4b" in responses:
            counts["graph_only"] = int(counts["graph"] > counts["phase4b"])
            counts["phase4b_only"] = int(counts["phase4b"] > counts["graph"])
        totals.update(counts)
        by_condition.setdefault(r["condition"], Counter()).update(counts)
        outcomes.append(
            dict(
                condition=r["condition"],
                index=r["index"],
                expected=expected,
                **responses,
            )
        )
    return {"policy": policy, "totals": totals, "conditions": by_condition}, outcomes


def measure_space(rows):
    by_condition, outcomes = {}, []
    for r in rows:
        try:
            result = locate(r["task"])
        except ValueError:
            result = {"answer": "Unsupported"}
        correct = all(result.get(k) == v for k, v in r["expected"].items())
        counts = by_condition.setdefault(r["condition"], Counter())
        counts.update(
            cases=1,
            correct=int(correct),
            unsupported=int(result["answer"] == "Unsupported"),
        )
        outcomes.append(
            {
                "condition": r["condition"],
                "index": r["index"],
                "expected": r["expected"],
                "predicted": result,
                "correct": correct,
            }
        )
    return {
        "conditions": by_condition,
        "cases": len(rows),
        "correct": sum(x["correct"] for x in outcomes),
    }, outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minibench", type=Path)
    parser.add_argument("--seed", help="generate fresh logic and geometry conditions")
    parser.add_argument(
        "--committed", action="store_true", help="require the protocol seed"
    )
    parser.add_argument(
        "--baseline", type=Path, help="recorded Phase 4b comparison for this seed"
    )
    parser.add_argument(
        "--out", type=Path, help="prefix for summary and per-case results"
    )
    args = parser.parse_args()
    if args.committed and sha256((args.seed or "").encode()).hexdigest() != COMMITMENT:
        parser.error("seed differs from the commitment")
    if args.baseline and not args.seed:
        parser.error("baseline requires --seed")
    report = {"model_sha256": default_model().digest}
    details = {}
    known = known_cases()
    report["regression"], details["regression"] = score(known)
    if args.minibench:
        summary, _ = score(frozen_cases(args.minibench), "minibench")
        report["minibench"] = dict(summary, curriculum_sha256=MINIBENCH)
    if args.seed:
        logic, spatial = list(logic_cases(args.seed)), list(geometry_cases(args.seed))
        report.update(
            seed=args.seed,
            seed_sha256=sha256(args.seed.encode()).hexdigest(),
            logic_sha256=case_digest(logic),
            geometry_sha256=case_digest(spatial),
        )
        old = {p for row in known for p in row["prompts"]}
        new = {p for row in logic for p in row["prompts"]}
        report["unique_fresh_prompts"] = len(new)
        report["regression_overlap"] = len(new & old)
        if args.minibench:
            report["minibench_overlap"] = sum(
                p in new for row in frozen_cases(args.minibench) for p in row["prompts"]
            )
        if args.baseline:
            record = json.loads(args.baseline.read_text())
            if (
                record["checkpoint_sha256"] != PHASE4B
                or record["logic_sha256"] != report["logic_sha256"]
            ):
                raise ValueError("wrong baseline or test set")
            outputs = record["outputs"]
            if set(outputs) != {sha256(p.encode()).hexdigest() for p in new}:
                raise ValueError("baseline output coverage mismatch")
            for row in logic:
                row["phase4b"] = [
                    outputs[sha256(p.encode()).hexdigest()] for p in row["prompts"]
                ]
        report["fresh"], details["fresh"] = score(logic)
        report["geometry"], details["geometry"] = measure_space(spatial)
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.out:
        for suffix, obj in ((".json", report), (".cases.json", details)):
            Path(str(args.out) + suffix).write_text(
                json.dumps(obj, sort_keys=True, indent=2) + "\n"
            )


if __name__ == "__main__":
    main()
