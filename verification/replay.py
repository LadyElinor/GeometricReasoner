"""Recompute the published scores and inspect individual cases without PyTorch."""

import argparse
import json
import sys
from pathlib import Path
from subprocess import DEVNULL, run
from tempfile import TemporaryDirectory

from bench.fresh import geometry_cases, logic_cases
from geometric_reasoner import locate, solve

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
LOGIC = ("membership", "rewire", "interior", "irrelevant")
SPACE = ("consistent", "motion", "conflict", "disconnected")


def replay(seed, minibench=None):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        command = [
            sys.executable,
            "-m",
            "bench.evaluate",
            "--seed",
            seed,
            "--committed",
            "--baseline",
            str(REPORTS / "phase4b.json"),
            "--out",
            str(root / "evaluation"),
        ]
        if minibench:
            command.extend(["--minibench", str(minibench.resolve())])
        run(command, cwd=ROOT, check=True, stdout=DEVNULL)
        for name in ("evaluation.json", "evaluation.cases.json"):
            expected = json.loads((REPORTS / name).read_text())
            if name == "evaluation.json" and not minibench:
                del expected["minibench"], expected["minibench_overlap"]
            current = json.loads((root / name).read_text())
            if current != expected:
                raise SystemExit(f"replay mismatch in {name}")
        if minibench:
            policy = run(
                [sys.executable, "-m", "verification.policy", str(minibench.resolve())],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            if json.loads(policy.stdout) != json.loads(
                (REPORTS / "policy.json").read_text()
            ):
                raise SystemExit("readout policy mismatch")


def inspect_case(seed, condition, index):
    logic = condition in LOGIC
    dataset = logic_cases(seed) if logic else geometry_cases(seed)
    example = next(
        r for r in dataset if (r["condition"], r["index"]) == (condition, index)
    )
    if logic:
        recorded = json.loads((REPORTS / "evaluation.cases.json").read_text())["fresh"]
        row = next(
            r for r in recorded if (r["condition"], r["index"]) == (condition, index)
        )
        return {
            **example,
            "phase4b_recorded": row["phase4b"],
            "shortcut_recorded": row["shortcut"],
            "deductions": [solve(p, investigate=True) for p in example["prompts"]],
        }
    return {**example, "solution": locate(example["task"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--minibench",
        type=Path,
        help="also check the original archive and policy results",
    )
    group.add_argument(
        "--show", choices=LOGIC + SPACE, help="print one example with its evidence"
    )
    parser.add_argument(
        "--index", type=int, choices=range(32), default=0, metavar="0..31"
    )
    args = parser.parse_args()
    seed = json.loads((REPORTS / "evaluation.json").read_text())["seed"]
    if args.show:
        print(json.dumps(inspect_case(seed, args.show, args.index), indent=2))
        return
    replay(seed, args.minibench)
    print(
        "Verified the regression, new logic and geometry scores and all case records."
    )
    print("Phase 4b predictions were replayed from disk.")
    if args.minibench:
        print("Verified both policies on the original archive.")
    else:
        print("Skipped the external MiniBench archive. Pass --minibench to include it.")


if __name__ == "__main__":
    main()
