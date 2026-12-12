"""Optional second implementation for checking the labels and frozen scoring."""

import argparse
import json
import re
import sys
from hashlib import sha256
from pathlib import Path
from subprocess import check_output

from bench.evaluate import COMMITMENT, MINIBENCH, known_cases
from bench.fresh import logic_cases
from geometric_reasoner import solve

QSD = "97bbd423779f41859f4a05fd47658cad5cb86269"
SOPHONTIC = "df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60"


def qsd_answer(prompt):
    """A separate translation for the branch and comparison tasks only."""
    from qsd import Atom, Rule, apply_policy, closure, transitive_order_closure

    premises, question = prompt.rstrip(".").split("True or false: ")
    clauses = premises.strip(". ").split(". ")
    if " than " in question:
        left, _, rel, _, right = question.split()
        links, membership = [], {}
        for clause in clauses:
            if " are " in clause:
                a, relation, b = (
                    clause.lower().replace(" than ", " ").replace(" are ", " ").split()
                )
                if relation != rel:
                    raise ValueError("unexpected order")
                links.append((singular(a), singular(b)))
            else:
                name, _, _, kind = clause.split()
                membership[name] = kind
        order = transitive_order_closure(links)
        a, b = membership[left], membership[right]
        if ((a, b) in order) == ((b, a) in order):
            raise ValueError("no strict answer in this world")
        return str((a, b) in order)

    name, negative, target = re.fullmatch(r"(\w+) is (not )?(\w+)", question).groups()
    facts, rules = [], []
    for clause in clauses:
        if clause.startswith("Every "):
            src, modifier, dest = re.fullmatch(
                r"Every (\w+) is (a |not )?(\w+)", clause
            ).groups()
            rules.append(
                Rule((Atom(src, ("?x",)),), Atom(dest, ("?x",), modifier == "not "))
            )
        else:
            who, kind = re.fullmatch(r"(\w+) is an? (\w+)", clause).groups()
            facts.append(Atom(kind, (who,)))
    return apply_policy(
        closure(facts, rules),
        Atom(target, (name,), bool(negative)),
        mode="open_ternary",
    )


def singular(word):
    if word.endswith("uses"):
        return word.removesuffix("es")
    return word.removesuffix("s")


def validate(rows):
    answers = {}
    errors, count = [], 0
    for row in rows:
        for i, (prompt, expected) in enumerate(
            zip(row["prompts"], row["expected"], strict=True)
        ):
            if prompt not in answers:
                answers[prompt] = qsd_answer(prompt)
            if answers[prompt] != expected:
                errors.append([row["condition"], row["index"], i])
            count += 1
    return {
        "answer_events": count,
        "distinct_prompts": len(answers),
        "disagreements": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sophontic", type=Path)
    parser.add_argument("qsd", type=Path)
    parser.add_argument("seed")
    args = parser.parse_args()
    if sha256(args.seed.encode()).hexdigest() != COMMITMENT:
        parser.error("use the published seed")
    for path, commit in ((args.sophontic, SOPHONTIC), (args.qsd, QSD)):
        if (
            check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()
            != commit
        ):
            parser.error(f"use revision {commit} at {path}")
        sys.path.insert(0, str(path.resolve()))

    from perturbation_paradigm.io import load_pairs
    from perturbation_paradigm.scoring import PairPrediction, score_predictions

    archive = args.sophontic / "demo/data/curriculum/test-curriculum.jsonl"
    if sha256(archive.read_bytes()).hexdigest() != MINIBENCH:
        parser.error("unexpected archive")
    pairs = load_pairs(archive)

    def predict(side):
        return solve(side.prompt, policy="minibench")["answer"]

    predictions = {
        p.pair_id: PairPrediction(predict(p.original), predict(p.perturbed))
        for p in pairs
    }
    scores = score_predictions(pairs, predictions).to_dict()
    result = {
        "qsd_revision": QSD,
        "sophontic_revision": SOPHONTIC,
        "official_minibench_score": scores,
        "qsd_regression": validate(known_cases()),
        "qsd_fresh": validate(logic_cases(args.seed)),
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    if (
        result["qsd_regression"]["disagreements"]
        or result["qsd_fresh"]["disagreements"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
