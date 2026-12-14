import json
import unittest
from importlib.util import find_spec
from pathlib import Path

from discovery.attribution import annotate, explain


def docs(*texts):
    return [{"id": str(i), "origin": str(i), "text": t} for i, t in enumerate(texts)]


@unittest.skipUnless(find_spec("en_core_web_sm"), "optional English model")
class Attribution(unittest.TestCase):
    def test_names_and_roles_withdrawal_rebuild(self):
        packet = json.loads((Path(__file__).parents[1] / "examples/attribution.json").read_text())
        early = annotate(packet, retain=["a", "b"])
        self.assertEqual(early, annotate(packet[::-1], withdraw=["c"]))
        self.assertEqual(early, annotate(packet[:2]))
        self.assertEqual(len(early["reports"]), 2)
        speakers = [early["mentions"][r["speaker"]] for r in early["reports"]]
        self.assertEqual([s["kind"] for s in speakers], ["role", "surname"])
        self.assertEqual({s["person"] for s in speakers}, {"alice morgan"})
        self.assertEqual({s["via"] for s in speakers}, {"a:0:12"})
        self.assertEqual(speakers[0]["role_span"], [18, 23])
        full = annotate(packet)
        self.assertIsNone(full["mentions"][speakers[1]["id"]]["person"])
        short = annotate(packet[1:2])
        self.assertIsNone(short["mentions"][speakers[1]["id"]]["via"])
        self.assertEqual(full, annotate(packet[::-1]))

    def test_local_pronoun_and_competition(self):
        for intro, expected in [("Lena Ortiz spoke. ", "lena ortiz"),
                                ("Alice Morgan met John Lee. ", None),
                                ("Lena Ortiz spoke.\n\n", None)]:
            result = annotate(docs(intro + 'She said, “We agree.”'))
            r, = result["reports"]
            self.assertEqual(result["mentions"][r["speaker"]]["person"], expected)

    def test_nested_reports_and_negation(self):
        text = "Ann Smith said that John Lee denied that the door opened."
        graph = annotate(docs(text))
        a, b = graph["reports"]
        self.assertEqual(b["parents"], [a["event"]])
        self.assertEqual(text[slice(*b["content"])], "that the door opened")
        self.assertEqual([graph["mentions"][r["speaker"]]["person"]
                          for r in (a, b)], ["ann smith", "john lee"])
        self.assertTrue(b["embedded"])
        start = text.index("opened")
        info = explain(graph, {"source": "0", "verb": [start, start+6], "id": f"0:{start}"})
        self.assertEqual(info["reports"], [a, b])
        self.assertEqual(len(info["mentions"]), 2)
        self.assertNotIn("findings", graph)
        for word, key in [("did not", "negative"), ("might", "modal")]:
            r, = annotate(docs(f"Alice Morgan {word} say that the plan failed."))["reports"]
            self.assertTrue(r[key])

    def test_direct_speaker_signer_and_content_are_distinct(self):
        text = '“We agree,” said Alice Morgan.\n\nJohn Lee'
        graph = annotate(docs(text))
        r, = graph["reports"]
        s, = graph["signatures"]
        self.assertEqual(text[slice(*r["content"])], "We agree,")
        self.assertEqual(graph["mentions"][r["speaker"]]["person"], "alice morgan")
        self.assertEqual(graph["mentions"][s["signer"]]["person"], "john lee")
        self.assertFalse(annotate(docs("Alice Morgan arrived."))["signatures"])

    def test_refuse_annotations_as_input(self):
        record, = docs("Alice Morgan spoke.")
        with self.assertRaises(ValueError):
            annotate([{**record, "speaker": "alice"}])
        with self.assertRaises(ValueError):
            annotate([record], withdraw=["missing"])
        with self.assertRaises(ValueError):
            annotate([record, record])
