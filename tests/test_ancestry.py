from datetime import date
import unittest

from geometric_reasoner.ancestry import record, compare, audit


def row(id, parents=(), root=None, complete=True, admitted="2026-12-01"):
    return {"id":id,"admitted":admitted,"parents":list(parents),"root":root,
            "complete":complete,"basis":"synthetic-source:"+id}


def check(rows, through="2026-12-18"):
    return compare([record(x) for x in rows],"a","b",date.fromisoformat(through))


class Ancestry(unittest.TestCase):
    def test_common_ultimate_evidence_not_distinct_votes(self):
        z=check([row("a",["u"]),row("b",["v"]),row("u",["r"]),row("v",["r"]),row("r",root="one")])
        self.assertEqual(z["verdict"],"shared-declared-root")
        self.assertEqual(z["shared"],["one"])
        self.assertFalse(z["independence_established"])

    def test_disjoint_remains_review_only(self):
        z=check([row("a",root="one"),row("b",root="two")])
        self.assertEqual(z["verdict"],"disjoint-declared-roots")
        self.assertFalse(z["independence_established"])

    def test_unknown_and_incomplete_not_independent(self):
        for a in (row("a",["unknown"]),row("a",root="one",complete=False),row("a")):
            self.assertEqual(check([a,row("b",root="two")])["verdict"],"unresolved")

    def test_later_knowledge_not_backdated(self):
        r=[row("a",["r"]),row("b",root="one"),row("r",root="one",admitted="2026-12-19")]
        self.assertEqual(check(r)["verdict"],"unresolved")
        self.assertEqual(check(r,"2026-12-20")["verdict"],"shared-declared-root")

    def test_cycle_not_clean(self):
        z=check([row("a",["u"]),row("u",["a"]),row("b",root="two")])
        self.assertEqual(z["verdict"],"unresolved")

    def test_evidence_and_control_are_distinct(self):
        z=audit({"through":"2026-12-18","pair":["a","b"],
                 "evidence":[row("a",root="one"),row("b",root="two")],
                 "control":[row("a",root="owner"),row("b",root="owner")]})
        self.assertEqual(z["evidence"]["verdict"],"disjoint-declared-roots")
        self.assertEqual(z["control"]["verdict"],"shared-declared-root")

    def test_duplicate_record_rejected(self):
        with self.assertRaises(ValueError):
            check([row("a",root="one"),row("a",root="one"),row("b",root="two")])

    def test_shared_root_even_when_other_branch_unknown(self):
        z=check([row("a",["r","unknown"]),row("b",root="one"),row("r",root="one")])
        self.assertEqual(z["verdict"],"shared-declared-root")
        self.assertTrue(z["left"]["unresolved"])
