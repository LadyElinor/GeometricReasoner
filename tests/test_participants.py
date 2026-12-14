import unittest
from importlib.util import find_spec

from discovery.participants import normalize, resolve


def docs(*texts):
    return [{"id": str(i), "origin": str(i), "text": t} for i, t in enumerate(texts)]


class Normalization(unittest.TestCase):
    def test_middle_initial_competition(self):
        name = ("alex", "liu")
        a, b = ("alex", "m", "liu"), ("alex", "k", "liu")
        self.assertEqual(normalize([a, name])[a], name)
        self.assertNotEqual(normalize([a, b, name])[a], name)


@unittest.skipUnless(find_spec("en_core_web_sm"), "optional English reader")
class ParticipantIndex(unittest.TestCase):
    def test_spelling_does_not_resolve_competing_names(self):
        records = docs("Alice Morgan arrived.", "Morgan spoke.", "Ben Morgan arrived.")
        graph = resolve(records)
        key = "1:0:6"
        self.assertEqual(graph["review_links"][key]["basis"], "spelling_only")
        self.assertIsNone(graph["mentions"][key]["person"])
        reduced = resolve(records, withdraw=["2"])
        self.assertEqual(reduced, resolve(records[:2]))
        self.assertEqual(reduced["review_links"][key]["via"], "0:0:12")
        self.assertEqual(reduced["review_links"][key]["key"], "name:alice morgan")

    def test_roles_and_pronouns_never_link_by_spelling(self):
        graph = resolve(docs("She replied.", "She agreed."))
        for m in graph["review_links"].values():
            self.assertIsNone(m["key"])
