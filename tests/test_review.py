import json
import unittest
from copy import deepcopy
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "discovery/review"
REPORT = ROOT / "reports/review.json"
NUMPY = bool(find_spec("numpy"))
PARSER = NUMPY and bool(find_spec("en_core_web_sm"))
if NUMPY:
    import numpy as np

    from discovery.review.benchmark import evaluate, frozen
    from discovery.review.diagnostic import recount
    from discovery.review.rank import profiles, rank, review, snapshot, top
    from discovery.review.sap import rank_case


class Receipts(unittest.TestCase):
    def test_frozen_pair_list_and_individual_judgments(self):
        report = json.loads(REPORT.read_text())
        keys = json.loads((HERE / "pairs.json").read_text())
        self.assertEqual(len(keys), 67)
        self.assertEqual(report["exact_agreement"] + len(report["disagreements"]), len(keys))
        for name, expected in report["frozen"].items():
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), expected)
        self.assertEqual(sum(x["full"]["pool"] for x in report["cases"].values()), 3859)
        for case, data in report["cases"].items():
            self.assertTrue(data["withdrawal_verified"])
            self.assertTrue(data["reversed_restoration_verified"])
            self.assertEqual(set(data["reduced"]["sources"]),
                             set(data["full"]["sources"]) - set(data["withdraw"]))
            for anchor in data["reduced"]["anchors"]:
                self.assertIn(anchor.split(":")[0], data["reduced"]["sources"])
            self.assertEqual(set(data["labeled"]), {k for k, (c, *_) in keys.items() if c == case})
            for k, score in data["labeled"].items():
                for event in keys[k][1:]:
                    witness = data["witnesses"][event]
                    a, b = witness["span"]
                    x, y = witness["verb"]
                    self.assertTrue(a <= x < y <= b)
                if score:
                    self.assertTrue(score["veto"])
            for ids in data["inspected"].values():
                self.assertEqual(len(set(ids)), 5)

    @unittest.skipUnless(NUMPY, "optional ranker")
    def test_recount_from_saved_scores_and_judgments(self):
        report = json.loads(REPORT.read_text())
        self.assertEqual(frozen(), report["frozen"])
        keys = json.loads((HERE / "pairs.json").read_text())
        reviews = {k: json.loads((HERE / k).read_text()) for k in report["reviews"]}
        cases, pools = deepcopy(report["cases"]), {}
        for c, data in cases.items():
            pools[c] = {tuple(sorted(keys[k][1:])): v for k, v in data["labeled"].items() if v}
        result = evaluate(cases, pools, keys, reviews)
        self.assertEqual(cases, report["cases"])
        for key, value in result.items():
            self.assertEqual(value, report[key])
        for name, decisions in reviews.items():
            self.assertEqual(recount(report, decisions)["context"]["total"],
                             report["reviews"][name]["structured"]["total"])


def lookup(word):
    bits = sha256(word.encode()).digest()
    v = np.array(list(bits), dtype=float) - 128
    return v / np.linalg.norm(v)


@unittest.skipUnless(PARSER, "optional English reader")
class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.docs = [{"id": str(i), "origin": str(i), "text": t} for i, t in enumerate([
            "The committee approved the plan.", "The committee accepted the plan.",
            "The committee did not approve the plan.", "The committee rejected the plan."])]

    def test_reopening_and_retained_only_rebuild(self):
        graph, texts = snapshot(self.docs, retain=["0", "1"])
        early = rank(graph, texts, lookup)
        atom = graph["events"][0]["proposition"]["id"]
        self.assertEqual(graph["findings"][atom]["status"], "Supported")
        full, all_texts = snapshot(self.docs)
        before = deepcopy(full)
        receipt, scores = rank(full, all_texts, lookup)
        self.assertEqual(full, before)
        self.assertTrue(full["findings"][atom]["disjoint_conflict"])
        self.assertEqual(full["findings"][atom]["status"], "Conflict")
        self.assertNotEqual(early[0]["anchors"], receipt["anchors"])
        pair = next(iter(early[1]))
        self.assertNotEqual(early[1][pair]["context"], scores[pair]["context"])
        self.assertEqual(early, rank(*snapshot(self.docs[::-1], withdraw=["2", "3"]), lookup))
        self.assertEqual(early, rank(*snapshot(self.docs[:2]), lookup))
        self.assertEqual((receipt, scores), rank(*snapshot(self.docs[::-1]), lookup))
        results = review(full, all_texts, scores, "structured", 10)
        blocked = [p for p in results if p["veto"] == "polarity"]
        self.assertTrue(blocked)
        for p in blocked:
            self.assertNotEqual(p["left"]["positive"], p["right"]["positive"])
            for side in (p["left"], p["right"]):
                self.assertEqual(side["sentence"], all_texts[side["source"]][slice(*side["span"])])
        self.assertEqual(full, before)

    def test_losing_the_only_name_binding_removes_a_pair(self):
        docs = [{"id": str(i), "origin": str(i), "text": t} for i, t in enumerate([
            "Rae Kim, the editor, signed the log.", "The editor reviewed the log.",
            "Rae Kim approved the log."])]
        full, texts = snapshot(docs)
        _, scores = rank(full, texts, lookup)
        candidate = next(p for p in review(full, texts, scores, "row")
                         if {p["left"]["source"], p["right"]["source"]} == {"1", "2"})
        self.assertEqual(candidate["left"]["bindings"]["editor"][0][0], "0")
        reduced, texts = snapshot(docs, withdraw=["0"])
        self.assertEqual(rank(reduced, texts, lookup)[1], {})

    def test_modal_and_time_boundaries_survive_ranking(self):
        for text, reason in [
            ("The committee may accept the plan.", "modal"),
            ("The committee accepted the plan on May 2, 2024.", "time"),
            ("The committee accepted the plan if the panel agreed.", "conditional"),
        ]:
            with self.subTest(text=text):
                graph, texts = snapshot([self.docs[0], {**self.docs[1], "text": text}])
                before = deepcopy(graph)
                _, scores = rank(graph, texts, lookup)
                item, = review(graph, texts, scores, "structured")
                self.assertEqual(item["veto"], reason)
                self.assertEqual(before, graph)

    def test_fail_closed_and_degenerate(self):
        with self.assertRaises(ValueError):
            snapshot(self.docs, withdraw=["missing"])
        with self.assertRaises(ValueError):
            snapshot(self.docs + self.docs)
        graph, texts = snapshot(self.docs)
        with self.assertRaises(ValueError):
            rank(graph, {**texts, "0": "edited"}, lookup)
        self.assertEqual(rank(graph, texts, lambda _: None)[1], {})
        self.assertEqual(rank(*snapshot(self.docs, retain=[]), lookup)[1], {})
        self.assertEqual(profiles({}, []), {})
        x = np.ones(3)
        self.assertEqual(profiles({"a": (x, x), "b": (x, x)}, ["a", "b"]), {})
        scores = {k: {"explicit": False, "context": 0.5} for k in ("b", "a")}
        self.assertEqual(top(scores, "structured"), ["a", "b"])

    def test_local_case_bridge_does_not_receive_labels_or_withdrawn_rows(self):
        graph, texts = snapshot(self.docs, withdraw=["3"])
        with patch("discovery.review.sap.encode", return_value=(np.eye(3), [1])) as encode:
            receipt, scores = rank_case(graph, texts, "unused")
        rows = encode.call_args.args[0]
        self.assertEqual(len(rows), 3)
        self.assertFalse(any("rejected" in v["sentence"] or "label" in v for v in rows))
        self.assertEqual({v["positive"] for v in rows}, {"True", "False"})
        self.assertEqual(len(receipt["anchors"]), 1)
        self.assertEqual({v["veto"] for v in scores.values()}, {None, "polarity"})
