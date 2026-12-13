import importlib.util
import json
import unittest

from discovery.conditional import changes, construct, validate_paths
from discovery.induce import induce, key
from discovery.nixon.conditional_eval import OUTPUT
from discovery.nixon.evaluate import REPORT
from geometric_reasoner.conditions import applicability, meets_cutoff, remaining_days


def doc(name, text, origin=None):
    return {"id": name, "origin": origin or name, "text": text}


def path(graph):
    only, = graph["paths"].values()
    return only


class ConditionalGeometry(unittest.TestCase):
    def test_clock_precision(self):
        bound = {"date": "2024-05-24", "clock": "16:00", "inclusive": False}
        self.assertIsNone(meets_cutoff("2024-05-24", None, bound))
        self.assertTrue(meets_cutoff("2024-05-23", None, bound))
        self.assertFalse(meets_cutoff("2024-05-24", "16:00", bound))
        self.assertTrue(meets_cutoff("2024-05-24", "16:00", {**bound, "inclusive": True}))
        self.assertFalse(meets_cutoff("2024-05-24", None, {**bound, "clock": None}))

    def test_latest_prerequisite_and_alternatives(self):
        groups = [["2024-01-05", "2024-01-02"], ["2024-01-03"]]
        result = remaining_days("2024-01-01", "2024-01-05", 2, groups)
        self.assertEqual(result, {"days": 2, "ready": "2024-01-03", "fits": True})
        with self.assertRaises(ValueError):
            remaining_days("2024-01-01", "2024-01-05", -1, groups)

    def test_open_world(self):
        for op in ("pending", "until", "requires", "unless", "while"):
            self.assertIsNone(applicability([{"operator": op, "truth": "Unknown"}], True)["usable"])
        with self.assertRaises(ValueError):
            applicability([{"operator": "unsupported", "truth": "True"}], True)

    def test_post_exposure_receipt(self):
        report = json.loads(OUTPUT.read_text())
        baseline = json.loads(REPORT.read_text())
        self.assertEqual(report["source_hashes"], baseline["source_hashes"])
        phases = report["phases"]
        self.assertEqual(set(phases), set(baseline["phases"]))
        full = phases["full"]
        self.assertEqual((full["located"], full["exact"]), (38, 32))
        self.assertEqual(full["links"], baseline["phases"]["full"]["links"])
        self.assertEqual(list(full["witness_coverage"].values()).count("covered"), 8)
        self.assertEqual(full["dependencies"], {"stay_effect": True, "invocation": True})
        self.assertEqual(phases["without_opinion"]["dependencies"], {"stay_effect": True})
        self.assertFalse(phases["without_judicial_accounts"]["dependencies"])
        self.assertEqual(full["deadlines"], {"delivery_duty": True, "stay_condition": True})
        limit, = report["targets"]["stay_condition"]["cutoffs"]
        self.assertEqual((limit["clock"], limit["inclusive"]), ("16:00", False))
        self.assertTrue(report["targets"]["delivery_duty"]["cutoffs"][0]["inclusive"])
        self.assertTrue(all(p["usable"] is None for p in report["modal_paths"].values()))


@unittest.skipUnless(importlib.util.find_spec("en_core_web_sm"), "optional English parser")
class EnglishControls(unittest.TestCase):
    rule = doc("r", "If the sensor fails, the engineer may enter the room "
                    "from May 1, 2024 until May 4, 2024 for 2 days.")
    yes = doc("s", "The sensor fails.")
    no = doc("n", "The sensor does not fail.")

    def test_independent_reopening_and_removal(self):
        early = construct([self.rule, self.yes])
        later = construct([self.rule, self.yes, self.no])
        self.assertTrue(path(early)["usable"])
        self.assertIsNone(path(later)["usable"])
        self.assertEqual(path(later)["status"], "Conflict")
        self.assertTrue(next(iter(changes(early, later).values()))["reopened"])
        same = construct([self.rule, self.yes, {**self.no, "origin": "s"}])
        self.assertFalse(next(iter(changes(early, same).values()))["reopened"])
        self.assertEqual(construct([self.rule, self.yes]), early)
        self.assertEqual(path(construct([self.rule]))["status"], "Unknown")
        self.assertEqual(path(construct([self.rule, self.no]))["status"], "Blocked")
        self.assertFalse(construct([self.yes])["paths"])
        effect = next(e for e in early["events"] if e["guards"])
        self.assertEqual(early["findings"][key(effect)]["status"], "Unknown")

    def test_exceptions_and_expiry(self):
        rule = doc("a", "The engineer may enter the room unless the sensor fails.")
        self.assertEqual(path(construct([rule]))["status"], "Unknown")
        self.assertEqual(path(construct([rule, self.yes]))["status"], "Suspended")
        self.assertEqual(path(construct([rule, self.no]))["status"], "Active")
        limit = doc("b", "If the alarm sounds, the engineer must pause work "
                         "until the supervisor approves the plan.")
        alarm = doc("c", "The alarm sounds.")
        self.assertEqual(path(construct([limit, alarm]))["status"], "Unknown")
        end = doc("d", "The supervisor approves the plan.")
        self.assertEqual(path(construct([limit, alarm, end]))["status"], "Expired")

    def test_time_precision_and_inversion(self):
        rule = doc("r", "Should the panel approve the plan prior to 4:00 p. m., "
                        "Friday, May 24, 2024, the team may start work.")
        for hour, expected in (("", "Unknown"), ("at 3:59 p.m. ", "Active"),
                               ("at 4:00 p.m. ", "Unknown")):
            fact = doc("a", f"The panel approved the plan {hour}on May 24, 2024.")
            self.assertEqual(path(construct([rule, fact]))["status"], expected)

    def test_late_trigger_reduces_available_time(self):
        rule = doc("r", "Should the panel approve the plan before May 9, 2024, the team "
                        "may start work from May 1, 2024 until May 6, 2024 for 2 days.")
        for day, usable in [(4, True), (5, False)]:
            fact = doc("a", f"The panel approved the plan on May {day}, 2024.")
            result = path(construct([rule, fact]))
            self.assertEqual(result["status"], "Active")
            self.assertEqual(result["usable"], usable)

    def test_modal_repair_and_scope(self):
        text = ("If a manager believes that budgets are low she may properly, "
                "as was done here, postpone the meeting.")
        docs = [doc("a", text), doc("b", "The manager believes that budgets are high.")]
        before = induce(docs)
        graph = construct(docs)
        self.assertEqual(before, induce(docs))
        self.assertEqual(path(graph)["status"], "Unknown")
        e = next(e for e in graph["events"] if e["guards"])
        self.assertEqual(e["predicate"], "postpone")
        self.assertEqual(text[slice(*e["guards"][0]["span"])], text.split(" she")[0])
        e["guards"][0]["for"].append("unanchored")
        with self.assertRaises(ValueError):
            validate_paths(graph, docs)

    def test_no_promotion(self):
        negative = doc("n", self.rule["text"].replace("may enter", "must not enter"))
        self.assertIsNone(path(construct([negative, self.yes]))["usable"])
        for other in ("The pump fails.", "The sensor may fail.", "The sensor fails in the lab."):
            self.assertEqual(path(construct([self.rule, doc("o", other)]))["status"], "Unknown")
        with self.assertRaises(ValueError):
            construct([{**self.rule, "label": "injected"}])
