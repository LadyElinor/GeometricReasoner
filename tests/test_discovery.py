import importlib.util
import json
import unittest

from discovery.audit import audit
from discovery.induce import calendar, digest, induce, window
from discovery.nixon.evaluate import GOLD, HERE, REPORT, validate


class FrozenTransfer(unittest.TestCase):
    def test_frozen_inputs(self):
        self.assertEqual(digest((HERE.parent / "induce.py").read_text()),
                         "d89c0ff2a079ff9079b4d17d560cf1fe593440bf2f5d8a532460c23193de081c")
        self.assertEqual(digest((HERE / "anchors.json").read_text()),
                         "862c0117d717b1348a85e6d15814a148646fa00dc999dd2afc07dc5744aeeec0")
        self.assertEqual(digest((HERE / "paths.json").read_text()),
                         "5dd4e7765cb53a548980dd77dd8209abe3a18230a7b96c94691552cacd467359")

    def test_receipt_and_failures(self):
        r = json.loads(REPORT.read_text())
        full = r["phases"]["full"]
        self.assertEqual((full["anchors"], full["located"], full["exact"]), (40, 37, 29))
        self.assertEqual(sum(full["links"].values()), 4)
        self.assertEqual(r["alignment"]["stay_effect"]["missing"], ["condition"])
        self.assertEqual(r["summary"]["complete_time_fits"], 0)
        trace = list(map(json.loads, (REPORT.parent / "nixon-trace.jsonl").read_text().splitlines()))
        self.assertEqual(len(trace[0]["conflicts"]), 2)
        self.assertTrue(all(c["action"] == "withhold" for c in trace[0]["conflicts"]))
        for row in trace[1:]:
            anchor = GOLD[row["anchor"]]
            self.assertEqual(row["id"], f'{anchor["source"]}:{anchor["verb"]}')
            self.assertLessEqual(row["span"][0], anchor["verb"])
            self.assertGreater(row["span"][1], anchor["verb"])

    def test_no_labels_or_unsupported_clocks(self):
        with self.assertRaises(ValueError):
            induce([{"id": "a", "text": "An example.", "origin": "b", "labels": ["injected"]}])
        self.assertIsNone(calendar("yesterday"))
        self.assertIsNone(window([{"kind": "deadline", "date": "2025-01-01"}])["fits"])

    @unittest.skipUnless(importlib.util.find_spec("en_core_web_sm"), "optional English parser")
    def test_role_binding_disappears_with_source(self):
        intro = {"id": "a", "origin": "one", "text": "Rae Kim, the editor, received the letter."}
        acts = {"id": "b", "origin": "two", "text": "Kim signed the letter. The editor mailed the letter."}
        g = induce([intro, acts])
        self.assertEqual({e["actor"]["canonical"] for e in g["events"]}, {"rae kim"})
        self.assertEqual(len({e["predicate"] for e in g["events"]}), 3)
        self.assertFalse(induce([acts])["aliases"])
        validate(g, [intro, acts])
        g["events"][0]["span"][0] += 1
        with self.assertRaises(ValueError):
            validate(g, [intro, acts])

    @unittest.skipUnless(importlib.util.find_spec("en_core_web_sm"), "optional English parser")
    def test_audit_withholds_under_specified_conflict(self):
        docs = [{"id": str(i), "origin": str(i), "text": s} for i, s in enumerate(
            ["The panel spoke.", "The panel did not speak."])]
        graph = induce(docs)
        self.assertEqual(audit(graph)["conflicts"][0]["action"], "withhold")
