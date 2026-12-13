import json
import unittest
from copy import deepcopy

from cases.semantics.readers import engineering, legal
from cases.semantics.replay import REPORT, ROOT, compare, packets
from geometric_reasoner import semantic
from geometric_reasoner.relations import Relation, relation


class Semantic(unittest.TestCase):
    def setUp(self):
        self.packet = json.loads((ROOT / "examples/semantic.json").read_text())

    def test_no_promotion(self):
        for kind in ("approval", "mandate", "received", "notice", "promise"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                semantic({**self.packet, "rules": [[kind, "authorized_approval"]]})

    def test_issuer_and_receipt(self):
        packet = self.packet
        receipt = {"claim": "received", "role": "desk", "source": "dispatch"}
        packet["records"].append(receipt)
        result = semantic(packet)
        self.assertEqual(result["rejected"], [5])
        self.assertEqual(result["follow_up"]["receipt"]["status"], "Open")
        packet["records"].append({**receipt, "role": "reader", "source": "reply", "positive": False})
        self.assertEqual(semantic(packet)["follow_up"]["receipt"]["answer"], "False")
        packet["records"].append({**receipt, "role": "reader", "source": "second reply"})
        result = semantic(packet)
        self.assertEqual(result["follow_up"]["receipt"]["status"], "Open")
        self.assertEqual(result["findings"]["received"]["status"], "Conflict")

    def test_alternate_proof_and_withdrawal(self):
        packet = self.packet
        packet["records"].append({"claim": "mandate", "source": "revocation",
                                  "positive": False, "role": "supervisor"})
        self.assertEqual(semantic(packet)["findings"]["authorized_approval"]["status"], "Conditional")
        self.assertIsNone(semantic(packet)["windows"]["delivery"]["fits"])
        packet["records"].append({"claim": "authorized_approval", "source": "review", "role": "audit"})
        proof = semantic(packet)["findings"]["authorized_approval"]
        self.assertEqual(proof["status"], "Supported")
        self.assertEqual([s["source"] for s in proof["proof"]], ["review"])
        revised = semantic(packet, omit_sources=["review", "revocation"])
        self.assertEqual(revised["findings"]["authorized_approval"]["status"], "Supported")

    def test_timing(self):
        packet = self.packet
        self.assertTrue(semantic(packet)["windows"]["delivery"]["fits"])
        packet["windows"]["delivery"]["duration"] += 1
        self.assertFalse(semantic(packet)["windows"]["delivery"]["fits"])
        incomplete = semantic(packet, omit_roles=["supervisor"])
        self.assertEqual(incomplete["windows"]["delivery"]["status"], "Unknown")
        packet["records"][-1]["value"] = "2026-05-01T12:00Z"
        self.assertEqual(semantic(packet)["windows"]["delivery"]["status"], "Reversed")
        packet["records"][-1]["value"] = "2026-05-01T12:00"
        with self.assertRaises(ValueError):
            semantic(packet)

    def test_clock_conflict(self):
        self.packet["records"].append({"claim": "notice", "role": "desk", "source": "correction",
                                       "value": "2026-05-01T09:31-04:00"})
        result = semantic(self.packet)
        self.assertEqual(result["windows"]["delivery"]["status"], "Conflict")
        self.assertEqual(len(result["findings"]["notice"]["proof"]), 2)

    def test_same_join_follows_the_object_of_dissent(self):
        challenger, papers = deepcopy(packets())
        self.assertEqual(challenger["templates"], papers["templates"])
        for packet, objection, question in (
            (challenger, "personal_written_objection", "written_go_contested"),
            (papers, "challenges_remand", "remand_contested"),
        ):
            self.assertEqual(semantic(packet)["findings"][question]["answer"], "True")
            packet["claims"][objection][3] = "unrelated decision"
            self.assertEqual(semantic(packet)["findings"][question]["answer"], "Unknown")

    def test_unbound_variable(self):
        self.packet["templates"] = [[["evidence", "$other", "supports", "$decision"],
                                     ["disposition", "$actor", "issue", "$decision"]]]
        with self.assertRaises(ValueError):
            semantic(self.packet)

    def test_cross_case(self):
        challenger, papers = packets()
        result = compare(challenger, papers)
        report = json.loads(REPORT.read_text())
        for k, comparisons in result.items():
            self.assertEqual(report[k], comparisons)
            for v in comparisons.values():
                self.assertEqual(v["differences"], {})
                self.assertTrue(v.get("minutes_match", True))
        self.assertEqual(len(report["controls"]), 13)
        self.assertTrue(all(c["pass"] for c in report["controls"]))

    def test_source_and_actor_boundaries(self):
        challenger, papers = packets()
        flight = semantic(challenger)
        self.assertEqual(flight["findings"]["launch_acceptable"]["disputes"], ["basis_sufficient"])
        proof = flight["findings"]["cold_launch"]["proof"]
        self.assertEqual({p["role"] for p in proof if "role" in p}, {"operations", "thermal", "chart"})
        self.assertIsNone(flight["windows"]["halt"]["fits"])
        self.assertEqual(flight["follow_up"]["corrective_action"]["status"], "Open")
        no_key = semantic(challenger, omit_sources=["v5p943.jpg"])
        self.assertEqual(no_key["findings"]["oral_go_heard"]["answer"], "Unknown")
        self.assertEqual(semantic(papers)["follow_up"]["harm_inquiry"]["status"], "Open")
        papers["records"].append({"role": "white", "claim": "burden_unmet", "source": "copy"})
        stripped = semantic(papers, omit_sources=["court"])
        self.assertEqual(stripped["findings"]["post_result"]["answer"], "Unknown")
        self.assertEqual(stripped["rejected"], [len(papers["records"]) - 1])

    def test_shared_agreement(self):
        for clause in ["we agree", "I concur", "WE ASSENT."]:
            self.assertEqual(relation(clause), Relation("agree", True))
        for clause in ["we dissent", "I do not concur", "I personally disagree"]:
            self.assertEqual(relation(clause), Relation("agree", False))
        for clause in ["we might agree", "we agree only in part", "he says we agree"]:
            self.assertIsNone(relation(clause))

    def test_reader_scope(self):
        phrase = "Government had not met that burden. We concur."
        self.assertEqual(legal({"court": ["", phrase]})[0]["predicate"], "burden_unmet")
        self.assertFalse(legal({"court": ["", "So ordered. " + phrase]}))
        snippet = ("I personally disagree with some of the statements made in "
                   "Joe Kilminster's written summary stating that it was okay to fly")
        self.assertTrue(engineering({"v4p684a.jpg": snippet}))
        self.assertFalse(engineering({"v4p684a.jpg": snippet.replace("disagree", "agree")}))
