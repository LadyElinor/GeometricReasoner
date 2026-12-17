import unittest
from geometric_reasoner.realizability import Relation, check, opposite_triangle


class Realizability(unittest.TestCase):
    def test_binary_pairwise_not_joint(self):
        result = check(*opposite_triangle())
        self.assertTrue(result["local_pairwise_feasible"])
        self.assertEqual(result["status"], "unsatisfiable")
        self.assertEqual(result["examined"], 8)
        self.assertIsNone(result["witness"])

    def test_three_values_witness(self):
        result = check(*opposite_triangle(("0", "1", "2")))
        self.assertEqual(result["status"], "satisfiable")
        self.assertEqual(len(set(result["witness"].values())), 3)

    def test_bounded_search_is_not_proof(self):
        for budget in range(8):
            result = check(*opposite_triangle(), max_assignments=budget)
            self.assertEqual(result["status"], "unknown")

    def test_relation_semantics_not_geometry(self):
        ds, edges = opposite_triangle(("p", "q", "r"))
        ds["N"] = ("one",)
        for key in ("A", "B", "C"):
            edges.append(Relation(key+"N", key, "N", "maps to",
                                  frozenset((v,"one") for v in ds[key]), "toy mapping"))
        result = check(ds, edges)
        self.assertEqual(result["status"], "satisfiable")
        self.assertEqual(result["witness"]["N"], "one")

    def test_same_pair_conjunction(self):
        ds = {"A": ("0","1"), "B": ("0","1")}
        equal = frozenset({("0","0"),("1","1")})
        unequal = frozenset({("0","1"),("1","0")})
        rs = [Relation("first","A","B","eq",equal,"s1"),
              Relation("second","B","A","neq",unequal,"s2")]
        result = check(ds, rs)
        self.assertFalse(result["local_pairwise_feasible"])
        self.assertEqual(result["status"], "unsatisfiable")

    def test_self_relation_and_provenance(self):
        r = Relation("self","A","A","distinct",frozenset({("0","1")}),"s")
        result = check({"A": ("0","1")}, [r])
        self.assertFalse(result["local_pairwise_feasible"])
        self.assertEqual(result["relations"][0]["source"], "s")

    def test_invalid_domain_or_endpoint(self):
        with self.assertRaises(ValueError):
            check({"A":[]}, [])
        with self.assertRaises(ValueError):
            check({"A":["0"]}, [Relation("u","A","B","x",frozenset(),"s")])
        with self.assertRaises(ValueError):
            check({"A":["0"]}, [Relation("u","A","A","x",frozenset({("1","0")}),"s")])

    def test_empty_model_vacuous(self):
        self.assertEqual(check({}, [])["witness"], {})
        self.assertEqual(check({}, [], max_assignments=0)["status"], "unknown")
