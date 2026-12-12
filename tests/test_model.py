import json
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from subprocess import run

from bench.evaluate import known_cases, measure_space, score
from bench.fresh import geometry_cases, logic_cases
from geometric_reasoner import default_model, load, locate
from geometric_reasoner.train import fit


class Interface(unittest.TestCase):
    def test_training_and_checkpoint_validation(self):
        model = fit()
        self.assertEqual(default_model(), model)
        checkpoint = Path("geometric_reasoner/checkpoint.json")
        self.assertEqual(sha256(checkpoint.read_bytes()).hexdigest(), model.digest)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tampered.json"
            data = json.loads(model.encode())
            for override in (
                {"gate": [0, 0, 1]},
                {"gate": [True, -2, 1]},
                {"transport": [[1, 0, 0, 1], [0, 1, 1, 0]]},
                {"extra": 1},
            ):
                p.write_text(json.dumps(data | override))
                with self.assertRaises(ValueError):
                    load(p)

    def test_batch_continues_after_error_and_no_memory(self):
        requests = [
            {"prompt": "Bi is blue. True or false: Bi is blue."},
            {"prompt": "no question"},
            {"prompt": "True or false: Bi is blue."},
            json.loads(Path("examples/motion.json").read_text()),
        ]
        completed = run(
            [sys.executable, "-m", "geometric_reasoner", "batch"],
            check=False,
            text=True,
            input="\n".join(map(json.dumps, requests)),
            capture_output=True,
        )
        self.assertEqual(completed.returncode, 2)
        results = [json.loads(line) for line in completed.stdout.splitlines()]
        self.assertEqual(
            [r["answer"] for r in results], ["True", "Unsupported", "Unknown", "NE"]
        )
        self.assertEqual(results[-1], locate(requests[-1]))

    def test_known_regressions_and_scoring(self):
        summary, _ = score(known_cases())
        totals = summary["totals"]
        self.assertEqual(
            (totals["pairs"], totals["graph"], totals["phase4b"]), (272, 272, 142)
        )
        r = {
            "condition": "unit",
            "index": 0,
            "prompts": [
                "Bi is blue. True or false: Bi is blue.",
                "Bo is blue. True or false: Bi is blue.",
            ],
            "expected": ["True", "False"],
            "phase4b": ["True", "invalid"],
        }
        totals = score([r])[0]["totals"]
        for key in ("graph", "phase4b"):
            self.assertEqual(totals[key], 0)
            self.assertEqual(totals[key + "_abstentions"], 1)
            self.assertEqual(totals[key + "_correct_answers"], 1)

    def test_development_seed(self):
        rows = list(logic_cases("development"))
        summary, _ = score(rows)
        self.assertEqual(summary["totals"]["holds"], 32)
        self.assertEqual(summary["totals"]["graph"], 128)
        self.assertEqual(len({p for row in rows for p in row["prompts"]}), 256)
        spatial, _ = measure_space(list(geometry_cases("development")))
        self.assertEqual(spatial["correct"], 128)
