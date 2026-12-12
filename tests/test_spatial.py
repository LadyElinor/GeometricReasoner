import unittest
from fractions import Fraction
from itertools import permutations

from geometric_reasoner import locate
from geometric_reasoner.spatial import displacement


def edge(a, b, x, y, unit="m"):
    return {"from": a, "to": b, "delta": [x, y], "unit": unit}


def task(edges, start="a", end="c"):
    return {"from": start, "to": end, "edges": edges}


class Spatial(unittest.TestCase):
    def test_velocity_and_signed_path(self):
        v = {"velocity": [36, 0], "unit": "km/h", "duration": "0.5", "time_unit": "min"}
        path = [{"from": "a", "to": "b", **v}, edge("c", "b", 0, 400, "cm")]
        result = locate(task(path))
        self.assertEqual(result["answer"], "SE")
        self.assertEqual(result["path"], [1, -2])
        self.assertEqual(result["delta_m"], ["300", "-4"])
        self.assertEqual(result["squared_distance_m2"], "90016")
        reverse = locate(task(path, "c", "a"))
        self.assertEqual(reverse["answer"], "NW")
        self.assertEqual(reverse["path"], [2, -1])
        self.assertEqual(reverse["delta_m"], ["-300", "4"])
        v.update(unit="cm/s", duration="1/2", time_unit="h")
        self.assertEqual(displacement({"from": "a", "to": "b", **v}), (648, 0))

    def test_exact_loop_and_change_of_origin(self):
        for offset in (-2123, 0, 127):
            # Different absolute coordinates yield the same measured differences.
            a, b, c = offset, offset + 1, offset + 3
            edges = [
                edge("a", "b", str(Fraction(b - a, 3)), "0.1"),
                edge("b", "c", str(Fraction(c - b, 3)), "-100", "mm"),
                edge("a", "c", str(Fraction(b - a, 3) + Fraction(c - b, 3000)), 0),
            ]
            for ordering in permutations(edges):
                r = locate(task(list(ordering)))
                self.assertEqual(r["delta_m"], ["167/500", "0"])
                self.assertEqual(r["squared_distance_m2"], "27889/250000")
                self.assertEqual(r["answer"], "E")
        same = locate(task([], "z", "z"))
        self.assertEqual(same["answer"], "O")

    def test_consistency_checked_beyond_first_path(self):
        edges = [edge("a", "c", 0, 0), edge("a", "b", 1, 0), edge("c", "b", 1, "1/7")]
        for order in permutations(edges):
            r = locate(task(list(order)))
            self.assertEqual(r["answer"], "Conflict")

            def follow(path, r=r, order=order):
                pos = [0, 0]
                here = r["origin"]
                for index in path:
                    e = order[abs(index) - 1]
                    begin, end, sign = (
                        ("from", "to", 1) if index > 0 else ("to", "from", -1)
                    )
                    self.assertEqual(here, e[begin])
                    here = e[end]
                    for k in range(2):
                        pos[k] += sign * Fraction(e["delta"][k])
                self.assertEqual(here, r["point"])
                return pos

            p, q = map(follow, r["paths"])
            self.assertNotEqual(p, q)
            self.assertEqual(
                [str(x - y) for x, y in zip(p, q, strict=False)], r["residual_m"]
            )

    def test_underdetermined_and_local_conflict(self):
        edges = [edge("x", "x", 1, 0)]
        self.assertEqual(locate(task(edges))["answer"], "Unknown")
        self.assertEqual(locate(task(edges, "a", "x"))["answer"], "Conflict")
        self.assertEqual(
            locate(task(edges + [edge("a", "c", 1, 1, "km")]))["delta_m"],
            ["1000", "1000"],
        )

    def test_dimensional_and_input_checks(self):
        v = {
            "from": "a",
            "to": "c",
            "unit": "m/s",
            "velocity": [1, 2],
            "duration": 1,
            "time_unit": "s",
        }
        invalid = [
            edge("a", "c", 0, 0, "km/h"),
            edge("a", "c", False, 0),
            edge("a", "c", "1/0", 0),
            edge("a", "c", 0.1, 0),
            edge("a", "c", "1e100", 0),
            dict(v, unit="cm"),
            dict(v, time_unit="m"),
            dict(v, duration="-0.01"),
            dict(v, velocity=[0]),
            dict(v, delta=[1, 2]),
            {},
            None,
        ]
        for problem in invalid:
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                locate(task([problem]))
