import unittest
from itertools import permutations, product

from geometric_reasoner import default_model, solve
from geometric_reasoner.graph import Rule, propagate, verify_closure


class Reasoning(unittest.TestCase):
    def test_signed_properties(self):
        prefix = "Mina is a pilot. Every pilot is not cold. "
        self.assertEqual(
            solve(prefix + "True or false: Mina is cold.")["answer"], "False"
        )
        self.assertEqual(
            solve(prefix + "True or false: Mina is not cold.")["answer"], "True"
        )
        missing = prefix + "True or false: Mina is not warm."
        self.assertEqual(solve(missing)["answer"], "Unknown")
        self.assertEqual(solve(missing, policy="minibench")["answer"], "True")

    def test_negative_membership_and_type_separation(self):
        prefix = "Luz is a bird. Every bird is not a stone. Luz is stone. "
        self.assertEqual(
            solve(prefix + "True or false: Luz is a stone.")["answer"], "False"
        )
        self.assertEqual(
            solve(prefix + "True or false: Luz is stone.")["answer"], "True"
        )
        self.assertEqual(
            solve("Luz is not a bird. " + prefix + "True or false: Luz is a bird.")[
                "answer"
            ],
            "Conflict",
        )

    def test_grammar_adjectives_and_plural(self):
        for prop in ("nervous", "harmless", "anxious", "red"):
            prompt = f"Orpuses are cats. Cats are {prop}. Lin is an orpus. True or false: Lin is {prop}."
            self.assertEqual(solve(prompt)["answer"], "True")
        with self.assertRaisesRegex(ValueError, "unsupported premise"):
            solve("Ari is outside the tower. Ari is red. True or false: Ari is red.")
        with self.assertRaises(ValueError):
            solve("Ari is calm.")
        with self.assertRaises(ValueError):
            solve("True or false: Ari is calm.", policy="guess")

    def test_competing_paths_and_intervention(self):
        prefix = "Every fern is green. Every rose is not green. Fay is a rose. "
        q = "True or false: Fay is green."
        r = solve(prefix + q, investigate=True)
        self.assertEqual(r["answer"], "False")
        self.assertEqual([x["id"] for x in r["premises"]], [2, 3])
        self.assertEqual([x["premise"] for x in r["changes_on_removal"]], [2, 3])
        self.assertEqual(
            solve(prefix.replace("Fay is a rose", "Fay is a fern") + q)["answer"],
            "True",
        )
        both = solve(prefix + "Fay is a fern. " + q, investigate=True)
        self.assertEqual(both["answer"], "Conflict")
        self.assertEqual(len(both["goals"]), 2)
        self.assertEqual(
            {x["without"] for x in both["changes_on_removal"]}, {"True", "False"}
        )
        self.assertEqual(
            solve(prefix + "Fay is a fern. True or false: Fay is purple.")["answer"],
            "Unknown",
        )

    def test_redundant_paths(self):
        r = solve(
            "Bo is red. Bo is a cat. Every cat is red. True or false: Bo is red.",
            investigate=True,
        )
        self.assertTrue(r["steps"])
        self.assertEqual(r["changes_on_removal"], [])

    def test_joint_requires_both_and_readout_is_explicit(self):
        p = (
            "Every bird is quiet. Things that are both birds and pets are not quiet. "
            "Ida is a bird. "
        )
        q = "True or false: Ida is quiet."
        self.assertEqual(solve(p + q)["answer"], "True")
        joined = p + "Ida is a pet. " + q
        self.assertEqual(solve(joined)["answer"], "Conflict")
        specific = solve(joined, policy="minibench")
        self.assertEqual(specific["answer"], "False")
        self.assertEqual(specific["overridden"], ["ida+quiet"])

    def test_guard_uses_joint_result_in_any_order(self):
        rules = [
            "Kai is a cat.",
            "Kai is a pet.",
            "Every thing that is both a cat and a pet is calm.",
            "If a cat is calm then it is a friend.",
            "Each friend is kind.",
        ]
        for order in permutations(rules):
            result = solve(" ".join(order) + " True or false: Kai is kind.")
            self.assertEqual(result["answer"], "True")
            self.assertEqual(len(result["premises"]), 5)
        self.assertEqual(
            solve(
                "Kai is a cat. Every calm cat is a friend. True or false: Kai is a friend."
            )["answer"],
            "Unknown",
        )

    def test_cycles_and_depth(self):
        path = "Every a is a b. Every b is an a. "
        q = "True or false: Lin is a b."
        self.assertEqual(solve(path + q)["answer"], "Unknown")
        self.assertEqual(solve("Lin is an a. " + path + q)["answer"], "True")
        chain = " ".join(f"Every t{i} is a t{i + 1}." for i in range(1600))
        result = solve(f"{chain} Rin is a t0. True or false: Rin is a t1600.")
        self.assertEqual(len(result["steps"]), 1601)

    def test_strict_order(self):
        p = "Ari is taller than Bo. Bo is taller than Kai. Luz is older than Ari. "
        q = "True or false: Ari is taller than Kai."
        self.assertEqual(solve(p + q)["answer"], "True")
        self.assertEqual(
            solve(p + "True or false: Kai is taller than Ari.")["answer"], "False"
        )
        self.assertEqual(
            solve(p + "True or false: Kai is not taller than Ari.")["answer"], "True"
        )
        self.assertEqual(
            solve(p + "True or false: Ari is taller than Ari.")["answer"], "False"
        )
        self.assertEqual(
            solve(p + "True or false: Luz is taller than Kai.")["answer"], "Unknown"
        )
        self.assertEqual(
            solve(p + "Kai is taller than Ari. " + q)["answer"], "Conflict"
        )
        with self.assertRaises(ValueError):
            solve(p + "Cats are taller than dogs. " + q)

    def test_class_order_needs_both_endpoints(self):
        p = "Dogs are faster than cats. Cats are faster than rabbits. Jen is a dog. Bo is a rabbit. "
        r = solve(p + "True or false: Jen is faster than Bo.", investigate=True)
        self.assertEqual(r["answer"], "True")
        self.assertEqual(
            [x["without"] for x in r["changes_on_removal"]], ["Unknown"] * 4
        )


class Closure(unittest.TestCase):
    def test_reject_invalid_certificates(self):
        fact = Rule("a")
        rule = Rule("b", ("a",))
        for trace in ({"a": fact}, {"b": rule, "a": fact}, {"a": fact, "b": Rule("b")}):
            with self.assertRaises(ValueError):
                verify_closure([fact, rule], trace)
        cycle = Rule("a", ("a",))
        with self.assertRaises(ValueError):
            verify_closure([cycle], {"a": cycle})
        self.assertEqual(
            propagate([fact, Rule("b", ("a", "a"))], default_model())["b"].head, "b"
        )

    def test_all_three_node_digraphs_with_optional_join(self):
        # Every possible unary edge (including loops), fact set, and optional
        # binary join. Compute the intersection of ALL closed supersets directly.
        vertices = "abc"
        edges = [Rule(b, (a,)) for a, b in product(vertices, repeat=2)]
        possible = [
            frozenset(v for i, v in enumerate(vertices) if mask & (1 << i))
            for mask in range(8)
        ]
        checked = 0
        for mask in range(512):
            base = [e for i, e in enumerate(edges) if mask & (1 << i)]
            for join in ([], [Rule("c", ("a", "b"))]):
                rules = base + join
                closed = [
                    s
                    for s in possible
                    if all(r.head in s or not s.issuperset(r.body) for r in rules)
                ]
                for facts in possible:
                    expected = frozenset.intersection(
                        *(s for s in closed if s >= facts)
                    )
                    program = [Rule(v) for v in facts] + rules
                    trace = propagate(program, default_model())
                    verify_closure(program, trace)
                    self.assertEqual(trace.keys(), expected)
                    checked += 1
        self.assertEqual(checked, 8192)
