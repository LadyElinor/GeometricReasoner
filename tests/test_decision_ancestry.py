"""Synthetic integration controls; no real-world inference or identity merge."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest

from geometric_reasoner.ancestry import AncestryIndex, record
from geometric_reasoner.decision_review import review
from tests.test_ancestry import row
from tests import test_decision_review

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/decision-ancestry.json"


def fixture(evidence, control=(), reports=None, through="2026-12-18"):
    if reports is None:
        reports = [("a", "supports"), ("b", "supports")]
    return {
        "claims": {"observed": ["reviewer", "advised", "chair"],
                   "inference": ["warning", "caused", "delay"]},
        "reports": [
            {"claim": "observed", "origin": o, "position": p,
             "locator": "synthetic:" + o, "admitted": "2026-12-01"}
            for o, p in reports
        ],
        "ancestry": {"through": through, "evidence": list(evidence),
                     "control": list(control)},
        "receipt": [1, 1], "decision": [4, 4]
    }


def finding(packet):
    return review(packet)["findings"]["observed"]


class IntegratedAncestry(unittest.TestCase):
    def test_existing_synthetic_example(self):
        p = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        original = deepcopy(p)
        f = finding(p)
        self.assertEqual(f["declared_origin_count"], 2)
        self.assertEqual(f["ancestry"]["evidence"]["distinct_known_root_count"], 1)
        self.assertEqual(f["ancestry"]["evidence"]["shared_roots"],
                         {"original-wire": ["report-a", "report-b"]})
        self.assertEqual(f["ancestry"]["control"]["relation"], "unresolved")
        self.assertEqual(f["without"]["report-a"], "support reported")
        self.assertEqual(f["ancestry"]["withdrawals"]["evidence_root"]["original-wire"]["status"],
                         "unresolved")
        self.assertEqual(review(p)["findings"]["inference"]["status"], "unresolved")
        self.assertEqual(review(p)["timing"], "prior opportunity only")
        self.assertEqual(p, original)
        self.assertFalse(f["ancestry"]["evidence"]["independence_established"])

    def test_forwarded_email_and_descendant_withdrawal(self):
        p = fixture([row("a", root="message"), row("forward", ["a"]),
                     row("b", ["forward"])])
        w = finding(p)["ancestry"]["withdrawals"]
        self.assertEqual(w["evidence_node"]["a"]["removed_origins"]["supports"], ["a", "b"])
        self.assertEqual(w["evidence_node"]["forward"]["removed_origins"]["supports"], ["b"])
        self.assertEqual(w["evidence_root"]["message"]["status"], "unresolved")

    def test_repeated_testimony_and_conflicting_reports(self):
        p = fixture([row("a", ["testimony"]), row("b", ["testimony"]),
                     row("testimony", root="witness"), row("c", root="other")],
                    reports=[("a", "supports"), ("b", "opposes"), ("c", "opposes")])
        f = finding(p)
        self.assertEqual(f["status"], "conflict")
        w = f["ancestry"]["withdrawals"]["evidence_root"]["witness"]
        self.assertEqual(w["removed_origins"], {"supports": ["a"], "opposes": ["b"]})
        self.assertEqual(w["status"], "opposition reported")
        self.assertEqual(f["ancestry"]["evidence"]["roots_by_position"],
                         {"supports": ["witness"], "opposes": ["other", "witness"]})

    def test_shared_intelligence_source_and_common_control_separate(self):
        p = fixture([row("a", ["intel"]), row("b", ["intel"]), row("intel", root="asset")],
                    [row("a", root="agency"), row("b", root="agency", complete=False)])
        a = finding(p)["ancestry"]
        self.assertEqual(a["evidence"]["shared_roots"], {"asset": ["a", "b"]})
        self.assertEqual(a["control"]["shared_roots"], {"agency": ["a", "b"]})
        self.assertEqual(a["control"]["unresolved_by_origin"], {"b": ["incomplete:b"]})
        self.assertNotIn("agency", a["withdrawals"]["evidence_root"])

    def test_incomplete_provenance_does_not_certify_survival(self):
        p = fixture([row("a", ["secret", "unknown"]), row("secret", root="known"),
                     row("b", root="other", complete=False)])
        w = finding(p)["ancestry"]["withdrawals"]["evidence_root"]["known"]
        self.assertEqual(w["status"], "support reported")
        self.assertEqual(w["unresolved_survivors"], ["b"])
        self.assertFalse(w["independence_established"])

    def test_circular_references(self):
        p = fixture([row("a", ["x"]), row("x", ["a"]), row("b", root="other")])
        f = finding(p)["ancestry"]
        self.assertIn("cycle:a", f["evidence"]["unresolved_by_origin"]["a"])
        self.assertEqual(f["evidence"]["relation"], "unresolved")
        self.assertEqual(f["withdrawals"]["evidence_node"]["x"]["removed_origins"]["supports"],
                         ["a"])

    def test_independently_obtained_observations_remain_declarations(self):
        p = fixture([row("a", root="observation-a"), row("b", root="observation-b")],
                    [row("a", root="controller"), row("b", root="controller")])
        f = finding(p)["ancestry"]
        self.assertEqual(f["evidence"]["relation"], "disjoint-declared-roots")
        self.assertFalse(f["evidence"]["independence_established"])
        self.assertEqual(f["control"]["relation"], "shared-declared-root")
        self.assertEqual(f["withdrawals"]["evidence_root"]["observation-a"]["status"],
                         "support reported")

    def test_later_ancestry_and_later_or_unknown_reports(self):
        p = fixture([row("a", ["future"]), row("future", root="wire", admitted="2026-12-19"),
                     row("b", root="wire"), row("c", root="later")],
                    reports=[("a", "supports"), ("b", "supports"), ("c", "opposes"),
                             ("d", "opposes")])
        p["reports"][2]["admitted"] = "2026-12-19"
        p["reports"][3]["admitted"] = None
        r = review(p)
        self.assertEqual(r["ancestry_review"]["excluded_report_counts"], {"later": 1, "unknown": 1})
        f = r["findings"]["observed"]
        self.assertEqual(f["status"], "support reported")
        self.assertEqual(f["ancestry"]["evidence"]["traces"]["a"]["roots"], [])
        self.assertEqual(f["ancestry"]["withdrawals"]["evidence_root"]["wire"]["removed_origins"]["supports"],
                         ["b"])
        p["ancestry"]["through"] = "2026-12-19"
        f = finding(p)
        self.assertEqual(f["status"], "conflict")
        self.assertEqual(f["ancestry"]["withdrawals"]["evidence_root"]["wire"]["removed_origins"]["supports"],
                         ["a", "b"])

    def test_mixed_parent_report_is_not_split_or_promoted(self):
        p = fixture([row("a", ["x", "y"]), row("x", root="first"),
                     row("y", root="second"), row("b", root="third")])
        for root in ("first", "second"):
            self.assertEqual(finding(p)["ancestry"]["withdrawals"]["evidence_root"][root]
                             ["removed_origins"]["supports"], ["a"])

    def test_id_and_root_names_not_merged(self):
        p = fixture([row("a", root="b"), row("b", root="other")])
        w = finding(p)["ancestry"]["withdrawals"]
        self.assertEqual(w["evidence_node"]["b"]["removed_origins"]["supports"], ["b"])
        self.assertEqual(w["evidence_root"]["b"]["removed_origins"]["supports"], ["a"])

    def test_deep_chain(self):
        rows = [row(str(i), [str(i+1)]) for i in range(1500)]
        rows.append(row("1500", root="wire"))
        t = AncestryIndex(map(record, rows)).trace("0", date(2026, 12, 18))
        self.assertEqual(t["roots"], ["wire"])
        self.assertEqual(len(t["nodes"]), 1501)
        self.assertEqual(t["unresolved"], [])

    def test_readonly_source_reference(self):
        p = fixture([row("a", root="one"), row("b", root="two")])
        p["reports"][0]["source_ref"] = {"record_id": "atlas:abc", "sha256": "0"*64}
        f = finding(p)
        self.assertEqual(f["ancestry"]["report_rows"][0]["source_ref"], p["reports"][0]["source_ref"])
        f["ancestry"]["report_rows"][0]["source_ref"]["record_id"] = "edited"
        self.assertEqual(p["reports"][0]["source_ref"]["record_id"], "atlas:abc")
        p["reports"][0]["source_ref"]["sha256"] = "bad"
        with self.assertRaises(ValueError):
            review(p)

    def test_invalid_intake(self):
        for edit in ("duplicate", "padded", "missing_date", "invalid_date"):
            p = fixture([row("a", root="one"), row("b", root="two")])
            if edit == "duplicate":
                p["ancestry"]["evidence"].append(row("a", root="one"))
            elif edit == "padded":
                p["reports"][0]["origin"] = " a"
            elif edit == "missing_date":
                del p["reports"][0]["admitted"]
            else:
                p["reports"][0]["admitted"] = "20261201"
            with self.assertRaises(ValueError):
                review(p)

    def test_cli_integrated_example(self):
        p = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        result = test_decision_review.CommandTests().invoke(json.dumps(p))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), review(p))
