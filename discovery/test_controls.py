import importlib.util
import unittest

from .induce import induce, reopen


def doc(name, text, origin=None):
    return {"id": name, "text": text, "origin": origin or name}


@unittest.skipUnless(importlib.util.find_spec("en_core_web_sm"), "optional English parser")
class Discovery(unittest.TestCase):
    def test_reopen_and_withdraw(self):
        early = doc("a", "The sensor fails. If the sensor fails, the pump stops.")
        later = doc("b", "The sensor does not fail.")
        single, both = induce([early]), induce([early, later])
        changes = reopen(single, both)
        self.assertEqual({x["to"] for x in changes.values()}, {"Conflict", "Conditional"})
        self.assertTrue(any(x["disjoint_conflict"] for x in changes.values()))
        self.assertEqual(induce([early]), single)
        self.assertFalse(any(x["disjoint_conflict"] for x in
                             induce([early, {**later, "origin": "a"}])["findings"].values()))

    def test_scope(self):
        result = induce([doc("a", "The editor may review the file from May 1, 2024 until May 4, 2024 for 2 days. The editor must respond within three days.")])
        first, second = result["events"]
        self.assertTrue(first["window"]["fits"])
        self.assertIsNone(second["window"]["fits"])
        self.assertEqual({f["status"] for f in result["findings"].values()}, {"Unknown"})

    def test_voice(self):
        record = doc("a", "The panel approved the design. The design was approved by the panel.")
        graph = induce([record])
        self.assertEqual(len(graph["findings"]), 1)
        self.assertTrue(next(iter(graph["schema"].values()))["recurrent"])

    def test_repetition(self):
        record = doc("a", "The panel approved the design.")
        copy = {**record, "id": "b"}
        self.assertFalse(next(iter(induce([record, copy])["schema"].values()))["recurrent"])
