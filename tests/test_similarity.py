import json
import unittest
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "discovery/similarity/controls.json"
REPORT = ROOT / "reports/similarity.json"
NUMPY = bool(find_spec("numpy"))
PARSER = NUMPY and bool(find_spec("en_core_web_sm"))
if NUMPY:
    import numpy as np

    from discovery.context import construct
    from discovery.similarity.experiment import controls, evaluate
    from discovery.similarity.geometry import allow_update, features, fit, score
    from discovery.similarity.reader import compare, retrieve


class Receipt(unittest.TestCase):
    def test_freeze_and_negative_result(self):
        report = json.loads(REPORT.read_text())
        fingerprint = sha256(SAMPLES.read_bytes()).hexdigest()
        self.assertEqual(fingerprint, "2faf57372b1500900c7b1571ab4afe8083a785d57d5d0c21b208b382fb510849")
        self.assertEqual(report["controls_sha256"], fingerprint)
        for model in report["models"].values():
            self.assertEqual(model["selected"], "cosine")
            self.assertGreater(model["validation"]["protected"]["false_positives"], 0)
            self.assertLessEqual(model["fit"]["protected"]["max_drift"], 1e-9)
            for kind in ("related", "distractor"):
                self.assertEqual(sum(model["parsed"][kind].values()), 12)
        self.assertEqual(len(report["models"]["md"]["fit"]["collisions"]), 2)
        self.assertFalse(report["models"]["lg"]["fit"]["collisions"])
        self.assertEqual(set(report["cases"]), {"challenger", "pentagon", "nixon"})
        for case in report["cases"].values():
            self.assertTrue(case["unchanged"])
            for size in ("md", "lg"):
                arm = case[size]
                self.assertEqual(arm["pairs"], sum(arm["decisions"].values()))
                self.assertFalse(arm["review"])
                for ex in arm["blocked_examples"]:
                    self.assertIn(ex["blocked_by"], arm["decisions"])
                    for event, (start, end) in zip(ex["ids"], ex["spans"], strict=True):
                        source, offset = event.split(":")
                        self.assertIn(source, case["sources"])
                        self.assertTrue(start <= int(offset) < end)


@unittest.skipUnless(NUMPY, "optional numerical experiment")
class Geometry(unittest.TestCase):
    def test_equality_protection_and_floor(self):
        x = np.eye(3)
        y = np.array([1., 0., 1.])
        keep = np.stack([x[0], x[0]])
        delta, info = fit(x, y, keep)
        self.assertEqual(info["protected_rank"], 1)
        self.assertAlmostEqual(info["floor_sse"], 1)
        self.assertAlmostEqual(score(x[0], delta), 0)
        self.assertGreater(score(x[2], delta), 0.5)
        blocked, _ = fit(x, y, x)
        np.testing.assert_allclose(blocked, 0, atol=1e-12)

    def test_collision_and_symmetric_features(self):
        a, b = [1, 0], [0, 1]
        row = features(a, b)
        np.testing.assert_array_equal(row, features(b, a))
        delta, info = fit(np.stack([row, row]), [1, 0], np.empty((0, len(row))))
        self.assertAlmostEqual(info["floor_sse"], 0.5)
        self.assertGreaterEqual(info["fit_sse"], info["floor_sse"])
        self.assertTrue(np.isfinite(delta).all())

    def test_invalid_inputs_and_gate(self):
        for vector in ([0, 0], [np.nan, 1], [np.inf, 1]):
            with self.assertRaises(ValueError):
                features(vector, [0, 1])
        with self.assertRaises(ValueError):
            fit(np.eye(2), [0, 1], np.eye(2), -1)
        base = {"true_positives": 2, "false_positives": 0}
        improved = {**base, "true_positives": 3}
        self.assertTrue(allow_update(base, improved, 1e-12))
        self.assertFalse(allow_update(base, improved, 1e-7))
        self.assertFalse(allow_update(base, base, 0))
        self.assertFalse(allow_update(base, {**improved, "false_positives": 1}, 0))
        self.assertEqual(len(controls()["test"]), 12)


def packet(*texts):
    return [{"id": str(i), "origin": str(i), "text": t} for i, t in enumerate(texts)]


@unittest.skipUnless(PARSER, "optional English parser")
class ReviewBoundary(unittest.TestCase):
    def test_suggestion_has_provenance_and_no_graph_effect(self):
        docs = packet("Sponsors fund the program.", "The program is financed by sponsors.")
        graph = construct(docs)
        before = deepcopy(graph)
        lookup = {"fund": [1., 0.], "finance": [0.9, 0.1]}.get
        result = retrieve(graph, lookup, np.zeros(4))
        suggestion, = result["review"]
        self.assertEqual(graph, before)
        self.assertEqual(len(graph["findings"]), 2)
        for side in ("left", "right"):
            e = suggestion[side]
            text = docs[int(e["source"])]["text"]
            self.assertEqual(sha256(text[slice(*e["span"])].casefold().encode()).hexdigest(), e["passage"])
        self.assertFalse(retrieve(construct(docs[:1]), lookup, np.zeros(4))["review"])

    def test_structural_veto_precedes_similarity(self):
        def forbidden(_):
            self.fail("attempted scoring after a structural veto")

        subject = "The board approved the plan."
        for other, reason in [
            ("The board did not accept the plan.", "polarity"),
            ("The board may accept the plan.", "modal"),
            ("The board accepted the plan if the student agreed.", "conditional"),
            ("The plan accepted the board.", "participants"),
            ("The board accepts the plan.", "tense"),
        ]:
            graph = construct(packet(subject, other))
            a, b = graph["events"][:2]
            self.assertEqual(compare(a, b, forbidden, None), (reason, None))
        for left, right, reason in [
            ("The board approved some plans.", "The board accepted all plans.", "scope"),
            ("The board approved the plan on May 2, 2024.",
             "The board accepted the plan on May 3, 2024.", "time"),
            ("The board asked the teacher to leave.", "The board told the teacher to stay.", "clause")
        ]:
            a, b = construct(packet(left, right))["events"]
            self.assertEqual(compare(a, b, forbidden, None), (reason, None))

    def test_missing_and_colliding_vectors_abstain(self):
        g = construct(packet("Sponsors fund the program.", "Sponsors finance the program."))
        a, b = g["events"]
        self.assertEqual(compare(a, b, lambda _: None, None)[0], "unknown_vector")
        self.assertEqual(compare(a, b, lambda _: [1, 0], None)[0], "identical_vectors")

    @unittest.skipUnless(find_spec("en_core_web_md") and find_spec("en_core_web_lg"),
                         "both optional vector tables")
    def test_real_vectors_reproduce_both_fits(self):
        from discovery.similarity.benchmark import rounded
        report = json.loads(REPORT.read_text())
        for size in ("md", "lg"):
            result, _, _ = evaluate(size)
            self.assertEqual(rounded(result), report["models"][size])
