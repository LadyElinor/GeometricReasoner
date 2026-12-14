import importlib.util
import json
import unittest

from discovery.conditional import changes
from discovery.context import construct, replay, validate_context
from discovery.induce import reopen
from discovery.nixon.context_eval import OUTPUT
from discovery.nixon.evaluate import REPORT


def record(i, text, origin=None):
    return {"id": str(i), "origin": origin or str(i), "text": text}


def packet(*texts):
    return [record(i, text) for i, text in enumerate(texts)]


def atom(e):
    return e["proposition"]["id"]


def only_path(graph):
    path, = graph["paths"].values()
    return path["status"]


@unittest.skipUnless(importlib.util.find_spec("en_core_web_sm"), "optional English parser")
class Context(unittest.TestCase):
    def test_same_action_different_voice_and_name(self):
        docs = packet("The log was signed by Rae Kim.", "Rae Kim, the editor, signed the log.",
                      "Kim signed the log.", "The editor signed the log.")
        graph = construct(docs)
        self.assertEqual(len({atom(e) for e in graph["events"]}), 1)
        self.assertEqual(graph["aliases"]["editor"]["spans"], [["1", 0, 19]])
        reduced = construct([docs[i] for i in (0, 2, 3)])
        self.assertNotIn("editor", reduced["aliases"])
        self.assertEqual(len(reduced["findings"]), 2)
        ambiguous = construct(docs + [record(4, "Jane Kim, the editor, signed the log.")])
        self.assertNotIn("kim", ambiguous["aliases"])
        self.assertNotIn("editor", ambiguous["aliases"])

    def test_different_scope_not_a_contradiction(self):
        pairs = [
            ("The board approved the plan.", "The plan did not approve the board."),
            ("The board approved the plan on May 2, 2024.",
             "The board did not approve the plan on May 3, 2024."),
            ("The panel said that the board did not approve the plan.",
             "The panel did not say that the board approved the plan."),
            ("The panel said that the pump failed.", "The panel did not say that the pump stopped."),
            ("The panel approved the request to sell the pump.",
             "The panel did not approve the request to repair the pump."),
            ("The panel approved the plan.", "The panel did not approve the plan and the budget."),
            ("The panel approved the plan.", "The panel does not approve the plan."),
            ("The panel approved the plan.", "The panel may not approve the plan."),
        ]
        for left, right in pairs:
            with self.subTest(left=left, right=right):
                graph = construct(packet(left, right))
                self.assertFalse(any(f["status"] == "Conflict" for f in graph["findings"].values()))
                a, b = [e for e in graph["events"] if not e["embedded"]]
                self.assertNotEqual(atom(a), atom(b))

    def test_retains_genuine_conflict(self):
        graph = construct(packet("The panel approved the plan.", "The plan was not approved by the panel."))
        finding, = graph["findings"].values()
        self.assertEqual(finding["status"], "Conflict")
        self.assertTrue(finding["disjoint_conflict"])

    def test_report_content_controls_reopening(self):
        rule, yes, other, no = packet(
            "If the panel confirms that the pump failed, the engineer may enter the room.",
            "The panel confirms that the pump failed.",
            "The panel does not confirm that the pump stopped.",
            "The panel does not confirm that the pump failed.")
        early = construct([rule, yes, other])
        self.assertEqual(only_path(early), "Active")
        self.assertEqual(only_path(construct([rule, other])), "Unknown")
        for e in early["events"]:
            if e["predicate"] in ("fail", "stop", "enter"):
                self.assertEqual(early["findings"][atom(e)]["status"], "Unknown")
        full = construct([rule, yes, other, no])
        self.assertEqual(only_path(full), "Conflict")
        self.assertTrue(next(iter(changes(early, full).values()))["reopened"])
        self.assertEqual(len(reopen(early, full)), 1)
        self.assertEqual(construct([rule, yes, other]), early)
        same = construct([rule, yes, {**no, "origin": "1"}])
        self.assertFalse(next(iter(changes(early, same).values()))["reopened"])

    def test_conditional_support_and_withdrawal(self):
        docs = packet("If the sensor fails, the pump stops.", "The sensor fails.",
                      "The sensor does not fail.")
        full = construct(docs)
        self.assertEqual({p["status"] for p in full["findings"].values()}, {"Conditional", "Conflict"})
        self.assertEqual({p["status"] for p in construct(docs[:2])["findings"].values()}, {"Supported"})

    def test_coordinated_mentions_preserve_actions(self):
        graph = construct(packet("The sender issued a recommendation and a memo.",
                                 "The school received the memo."))
        left, right = graph["events"]
        self.assertNotEqual(atom(left), atom(right))
        self.assertEqual([m["kind"] for m in left["mentions"] if m["role"] == "object"],
                         ["direct", "coordinate"])
        self.assertEqual(left["mentions"][-1]["group"], right["mentions"][-1]["group"])

    def test_ambiguous_reference_does_not_pick_the_last(self):
        graph = construct(packet("The deputy filed a request to repair the pump and a request "
                                 "to repair the motor. This request arrived."))
        requests = [m for e in graph["events"] for m in e["mentions"] if m["head"] == "request"]
        self.assertEqual(len(requests), 3)
        self.assertNotEqual(requests[0]["group"], requests[1]["group"])
        self.assertIsNone(requests[-1]["antecedent"])

    def test_replay_and_provenance(self):
        docs = packet("The panel confirmed that the pump failed.")
        g = construct(docs)
        replay(g, docs)
        fragment = g["events"][0]["proposition"]["parts"][0]
        original = fragment["digest"]
        fragment["digest"] = "invalid"
        with self.assertRaises(ValueError):
            replay(g, docs)
        fragment["digest"] = original
        fragment["span"][0] = -1
        with self.assertRaises(ValueError):
            validate_context(g, docs)
        with self.assertRaises(ValueError):
            construct([{**docs[0], "labels": []}])

    def test_dependency_on_role_witness(self):
        graph = construct(packet("Rae Kim, the editor, signed the log.",
                                 "The editor did not sign the log."))
        finding, = graph["findings"].values()
        self.assertEqual(finding["status"], "Conflict")
        self.assertFalse(finding["disjoint_conflict"])

    def test_partitive_is_not_all(self):
        graph = construct(packet("Some, but not all, of the samples were measured.",
                                 "All samples were measured."))
        part, whole = graph["events"]
        self.assertNotEqual(atom(part), atom(whole))
        self.assertEqual([m["kind"] for m in part["mentions"]], ["partitive"])
        self.assertTrue(part["proposition"]["opaque"])

    def test_undated_guards_respect_tense(self):
        rule, past, current = packet("If the sensor fails, the engineer may enter the room.",
                                     "The sensor failed.", "The sensor fails.")
        self.assertEqual(only_path(construct([rule, past])), "Unknown")
        self.assertEqual(only_path(construct([rule, current])), "Active")

    def test_shared_negation_and_modal_never_prove_action(self):
        for text in ("The panel will not approve or sign the plan.",
                     "The engineer may review and sign the form.",
                     "The team did not clean or repair the pump."):
            with self.subTest(text=text):
                graph = construct(packet(text))
                first, second = graph["events"]
                self.assertTrue(second["embedded"])
                self.assertEqual(second["proposition"]["parts"][0]["role"], "shared_clause")
                self.assertEqual(graph["findings"][atom(second)]["status"], "Unknown")

    def test_timed_guard_still_limits_a_permission(self):
        rule, fact = packet("Should the panel approve the plan before May 9, 2024, the team "
                            "may start work from May 1, 2024 until May 6, 2024 for 2 days.",
                            "The panel approved the plan on May 5, 2024.")
        path, = construct([rule, fact])["paths"].values()
        self.assertEqual(path["status"], "Active")
        self.assertFalse(path["usable"])


class ContextReceipt(unittest.TestCase):
    def test_measured_targets_are_separate_from_single_role_score(self):
        report = json.loads(OUTPUT.read_text())
        baseline = json.loads(REPORT.read_text())
        self.assertEqual(report["source_hashes"], baseline["source_hashes"])
        self.assertEqual(report["phases"].keys(), baseline["phases"].keys())
        full = report["phases"]["full"]
        self.assertEqual(full["single_role"], {"complete": 32, "links": 4, "coverage": 8})
        self.assertEqual((full["eligible"], full["complete"]), (40, 36))
        self.assertEqual(sum(full["links"].values()), 6)
        self.assertEqual(sum(full["coverage"].values()), 9)
        self.assertEqual(set(full["modal_status"].values()), {"Unknown"})
        self.assertFalse(full["links"]["same_production"])
        self.assertFalse(full["conflicts"])
        self.assertEqual(len(report["cross_document"]), 2)
        self.assertTrue(all(e["embedded"] and e["status"] == "Unknown"
                            for group in report["cross_document"] for e in group))
        self.assertEqual(len(report["prior_alerts"]), 2)
        for alert in report["prior_alerts"]:
            self.assertFalse(alert["same_proposition"])
            complements = [{p["digest"] for p in side["parts"] if p["role"] == "ccomp"}
                           for side in alert["spans"].values()]
            self.assertTrue(all(complements))
            self.assertTrue(complements[0].isdisjoint(complements[1]))

    def test_local_chain_withdraws_with_opinion(self):
        report = json.loads(OUTPUT.read_text())
        endpoints = report["link_endpoints"]
        first, claim, denial = (endpoints[k + ".object"] for k in ("filed", "privilege_claim", "denial"))
        self.assertEqual(first["kind"], "coordinate")
        self.assertEqual(first["id"], claim["antecedent"])
        self.assertEqual(claim["id"], denial["antecedent"])
        for link in ("motion_to_claim", "motion_to_denial"):
            self.assertTrue(report["phases"]["full"]["links"][link])
            self.assertNotIn(link, report["phases"]["without_opinion"]["links"])
