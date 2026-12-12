import unittest
from itertools import product

from geometric_reasoner import solve


class EvidenceQualification(unittest.TestCase):
    def test_receipt_dispute_survives_into_finding_and_removal(self):
        prompt = (
            "Ada is a recipient. Ada is not a recipient. Ada is a delegate. "
            "Every thing that is both a recipient and a delegate is authorized. "
            "True or false: Ada is authorized."
        )
        result = solve(prompt, investigate=True)
        finding = result["finding"]
        self.assertEqual((result["answer"], finding["status"]), ("True", "Conditional"))
        self.assertIn("ada is a recipient", finding["text"])
        [clash] = finding["disputes"]
        self.assertEqual([s["premise"] for s in clash["for_steps"]], [1])
        self.assertEqual([s["premise"] for s in clash["against_steps"]], [2])
        self.assertEqual({p["id"] for p in finding["premises"]}, {1, 2, 3, 4})
        removals = {
            p["premise"]: (p["without_answer"], p["without_status"])
            for p in result["finding_changes_on_removal"]
        }
        self.assertEqual(removals[2], ("True", "Supported"))
        self.assertEqual(removals[1], ("Unknown", "Unknown"))
        self.assertNotIn(2, {p["premise"] for p in result["changes_on_removal"]})

    def test_negative_query_and_acyclic_redundancy(self):
        clauses = [
            "Uma is a pilot.",
            "Uma is not a pilot.",
            "Every pilot is calm.",
            "Uma is an officer.",
            "Every officer is a steward.",
            "Every steward is calm.",
        ]
        # The route through pilot is shorter and chosen by the raw agenda.
        for order in (clauses, clauses[::-1]):
            for neg, answer in (("", "True"), ("not ", "False")):
                result = solve(" ".join(order) + f" True or false: Uma is {neg}calm.")
                finding = result["finding"]
                self.assertEqual(
                    (result["answer"], finding["status"]), (answer, "Supported")
                )
                self.assertEqual(
                    {x["claim"] for x in finding["disputes"]}, {"uma is a pilot"}
                )
                self.assertEqual(
                    {s["claim"] for s in finding["steps"]},
                    {"uma/officer", "uma/steward", "uma+calm"},
                )

    def test_all_paths_may_have_different_disputes(self):
        program = (
            "Ada is a nurse. Ada is not a nurse. Ada is a pilot. Ada is not a pilot. "
            "Every nurse is calm. Every pilot is calm. True or false: Ada is calm."
        )
        finding = solve(program)["finding"]
        self.assertEqual(finding["status"], "Conditional")
        self.assertEqual(
            {x["claim"] for x in finding["disputes"]},
            {"ada is a nurse", "ada is a pilot"},
        )

    def test_circular_support_cannot_substitute_for_a_clean_proof(self):
        result = solve(
            "Jo is a clerk. Jo is not a clerk. Every clerk is a signer. "
            "Every signer is a witness. Every witness is a signer. True or false: Jo is a witness."
        )
        self.assertEqual(result["finding"]["status"], "Conditional")

    def test_two_class_property_and_direct_property_share_opposites(self):
        program = (
            "Ida is a pilot. Ida is a guide. Every thing that is both a pilot and a guide is calm. "
            "Ida is not calm. If a guide is calm then it is a witness. "
        )
        for policy in ("open", "minibench"):
            q = solve(program + "True or false: Ida is not a witness.", policy=policy)
            self.assertEqual(
                (q["answer"], q["finding"]["status"]), ("False", "Conditional")
            )
            [dispute] = q["finding"]["disputes"]
            self.assertEqual(dispute["for_steps"][-1]["claim"], "ida&+calm")
            self.assertEqual(dispute["against_steps"][-1]["claim"], "ida-calm")
        result = solve(program + "True or false: Ida is calm.")
        self.assertEqual(result["finding"]["status"], "Conflict")
        result = solve(program + "True or false: Ida is calm.", policy="minibench")
        self.assertEqual(
            (result["answer"], result["finding"]["status"]), ("True", "Policy override")
        )
        self.assertEqual(len(result["finding"]["disputes"]), 1)

    def test_absence_and_unrelated_conflict(self):
        evidence = "Lin is calm. Lin is not calm. "
        for q, status, answer, policy in [
            ("Lin is tall.", "Unknown", "Unknown", "open"),
            ("Lin is not tall.", "Policy default", "True", "minibench"),
            ("Lin is taller than Lin.", "Supported", "False", "open"),
        ]:
            result = solve(evidence + "True or false: " + q, policy=policy)
            self.assertEqual(
                (result["answer"], result["finding"]["status"]), (answer, status)
            )
            self.assertFalse(result["finding"]["disputes"])
        self.assertEqual(
            solve(evidence + "Lin is a pilot. True or false: Lin is a pilot.")[
                "finding"
            ]["disputes"],
            [],
        )

    def test_order_cycle_inside_a_path(self):
        p = "Ada is taller than Bo. Bo is taller than Cal. Cal is taller than Bo. Cal is taller than Dee. "
        result = solve(p + "True or false: Ada is taller than Dee.")
        self.assertEqual(
            (result["answer"], result["finding"]["status"]), ("True", "Conditional")
        )
        [forward, back] = result["finding"]["disputes"]
        self.assertEqual(
            (forward["for_premises"], forward["against_premises"]), ([2], [3])
        )
        self.assertEqual((back["for_premises"], back["against_premises"]), ([3], [2]))
        fresh = solve(
            p + "Ada is taller than Dee. True or false: Ada is taller than Dee."
        )
        self.assertEqual(fresh["finding"]["status"], "Supported")
        self.assertEqual(
            [s["premise"] for s in fresh["finding"]["steps"] if s["premise"]], [5]
        )
        conflict = solve(p + "True or false: Bo is taller than Cal.")
        self.assertEqual(conflict["finding"]["status"], "Conflict")

    def test_disputed_endpoint_of_a_class_comparison(self):
        result = solve(
            "Pilots are faster than guides. June is a pilot. June is not a pilot. "
            "Uma is a guide. True or false: June is faster than Uma."
        )
        self.assertEqual(result["finding"]["status"], "Conditional")

    def test_many_routes_through_a_single_disputed_fact(self):
        # Each diamond doubles the proof count. All 2**128 paths pass through t0.
        facts = ["Jo is a t0.", "Jo is not a t0."]
        for i in range(128):
            for branch in ("left", "right"):
                facts += [
                    f"Every t{i} is a {branch}{i}.",
                    f"Every {branch}{i} is a t{i + 1}.",
                ]
        q = "True or false: Jo is a t128."
        conditional = solve(" ".join(facts + [q]))
        self.assertEqual(conditional["finding"]["status"], "Conditional")
        self.assertEqual(len(conditional["finding"]["disputes"]), 1)
        independent = solve(" ".join(facts + ["Jo is a t128.", q]))
        self.assertEqual(independent["finding"]["status"], "Supported")
        self.assertEqual(len(independent["finding"]["steps"]), 1)

    def test_order_components_against_all_three_vertex_graphs(self):
        from geometric_reasoner.findings import _components

        vertices = ("a", "b", "c")
        candidates = list(product(vertices, repeat=2))
        for mask in range(512):
            graph = {v: [] for v in vertices}
            reachable = {(v, v) for v in vertices}
            for line, (a, b) in enumerate(candidates, 1):
                if mask & (1 << (line - 1)):
                    graph[a].append((b, line))
                    reachable.add((a, b))
            for middle in vertices:
                for a, b in candidates:
                    if (a, middle) in reachable and (middle, b) in reachable:
                        reachable.add((a, b))
            component = _components(graph)
            for a, b in candidates:
                self.assertEqual(
                    component[a] == component[b],
                    (a, b) in reachable and (b, a) in reachable,
                )

    def test_every_combination_of_branch_evidence(self):
        # Independent truth table. The join requires a and b, the other route c.
        names = ("able", "briefed", "cleared")
        for conditions in product(range(4), repeat=3):
            facts = [
                f"Jo is {'not ' if neg else ''}a {name}."
                for condition, name in zip(conditions, names, strict=True)
                for neg, bit in ((False, 1), (True, 2))
                if condition & bit
            ]
            query = (
                "Every thing that is both an able and a briefed is eligible. "
                "Every cleared is eligible. True or false: Jo is eligible."
            )
            a, b, c = conditions
            raw = bool((a & b & 1) or (c & 1))
            clean = (a, b) == (1, 1) or c == 1
            expected = ("Supported" if clean else "Conditional") if raw else "Unknown"
            result = solve(" ".join(facts) + " " + query)
            self.assertEqual(result["finding"]["status"], expected, conditions)


if __name__ == "__main__":
    unittest.main()
