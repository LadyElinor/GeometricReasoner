import unittest
from datetime import date
from importlib.util import find_spec

from discovery.displays import field_index, headers, near_spellings
from discovery.guarded import analyze, guard
from discovery.review.attribution import guarded_mentions, with_attribution
from discovery.transfer.naming import grouping, naming
from tests.test_identity import item


def packet(*texts):
    return [
        {"id": str(i), "text": text, "origin": str(i)} for i, text in enumerate(texts)
    ]


class GuardTests(unittest.TestCase):
    def test_only_candidate_and_overlapping_windows(self):
        for doc in ("a", "b"):
            entries = {
                "a": item("a", "Ann Stone", neighbors=["pat", "lee"], terms=["budget"]),
                "b": item(
                    doc,
                    "Stone",
                    neighbors=["pat", "lee"] if doc == "a" else [],
                    terms=["budget"],
                ),
            }
            entries["b"]["baseline"] = "name:ann stone"
            choice = guard(entries, dict.fromkeys(entries))["b"]
            self.assertEqual(choice["key"], "spelling:stone")
            self.assertEqual(choice["reason"], "insufficient_evidence")
            self.assertEqual(choice["options"][0]["name"], "name:ann stone")

    def test_competing_titles_and_ties(self):
        entries = {
            "a": item("a", "Ann Stone", "Director"),
            "b": item("b", "Stone", "Chair"),
        }
        self.assertEqual(
            guard(entries, dict.fromkeys(entries))["b"]["basis"], "conflict"
        )
        entries["b"] = item("b", "Stone", "Director")
        self.assertEqual(
            guard(entries, dict.fromkeys(entries))["b"]["support"], "position"
        )
        entries["c"] = item("c", "Ben Stone", "Director")
        self.assertEqual(
            guard(entries, dict.fromkeys(entries))["b"]["reason"], "competing_names"
        )

    def test_network_requires_distinct_offsets_within_a_document(self):
        entries = {
            k: item(k, name, neighbors=["pat", "lee"], terms=["budget"])
            for k, name in (("a", "Ann Stone"), ("b", "Stone"))
        }
        self.assertEqual(
            guard(entries, dict.fromkeys(entries))["b"]["key"], "name:ann stone"
        )
        entries["b"]["source"] = "a"
        self.assertEqual(
            guard(entries, dict.fromkeys(entries))["b"]["basis"], "unresolved"
        )

    def test_opening_name_and_title_need_local_agreement(self):
        entries = {
            "a": item("d", "Ann Stone", terms=["review", "plan"]),
            "b": item("d", "Stone", terms=["review", "plan"]),
        }
        entries["b"]["span"] = [22, 27]
        entries["a"]["heading"] = [0, 15]
        self.assertEqual(guard(entries, {"d": None})["b"]["support"], "opening_name")
        del entries["a"]["heading"]
        for entry in entries.values():
            entry["title"] = {"word": "dr"}
        self.assertEqual(guard(entries, {"d": None})["b"]["support"], "local_title")
        entries["c"] = item("d", "Ben Stone")
        self.assertEqual(guard(entries, {"d": None})["b"]["basis"], "unresolved")

    def test_address_separator_and_inverted_spelling(self):
        rows, _ = headers(
            {"a": "To: Anne Stone <one@example.org>, Pat Lee <two@example.org>"}
        )
        self.assertEqual(
            [x["spelling"] for x in rows.values()], ["anne stone", "pat lee"]
        )

    def test_unsupported_pronoun_chain(self):
        graph = {
            "mentions": {
                "x": {"kind": "surname", "person": "ann stone", "via": "a"},
                "y": {"kind": "pronoun", "person": "ann stone", "via": "x"},
            }
        }
        result = guarded_mentions(
            graph, {}, {"x": {"key": "spelling:stone", "basis": "unresolved"}}
        )
        self.assertIsNone(result["mentions"]["x"]["person"])
        self.assertIsNone(result["mentions"]["y"]["person"])
        self.assertIsNone(result["review_links"]["y"]["key"])

    def test_perfect_grouping_with_wrong_name_and_missed_singleton(self):
        gold = {
            d: [{"person": person, "span": [0, 5]}]
            for d, person in zip("abc", "XXY", strict=True)
        }
        accepted = {"X": ["name:ann stone"], "Y": ["name:ben stone"]}
        decisions = {
            k: {"key": "name:ben stone", "basis": "context"} for k in ("a:0:5", "b:0:5")
        }
        result = {
            "mentions": {k: {"surface": "stone"} for k in decisions},
            "decisions": decisions,
        }
        self.assertEqual(grouping(gold, result)["scores"]["macro_f1"], 1)
        scores = naming(gold, decisions, accepted)
        self.assertEqual(scores["macro"]["wrong"], 0.5)
        self.assertEqual(scores["macro"]["missed"], 0.5)
        decisions["c:0:5"] = {"key": "spelling:stone"}
        self.assertEqual(naming(gold, decisions, accepted)["macro"]["unresolved"], 0.5)
        with self.assertRaises(ValueError):
            naming(gold, decisions, {"X": accepted["X"], "Y": accepted["X"]})

    def test_headers_preserve_offsets_and_ocr_alternatives(self):
        text = 'From: "Stone, Anne K" <one@example.org>\nTo: Anne K. Stone; Anna K. Stone\nCc: A; a@example.org\nSubject: Alex Stone'
        rows, _ = headers({"d": text})
        self.assertEqual(
            [text[slice(*r["span"])] for r in rows.values()],
            ["Stone, Anne K", "Anne K. Stone", "Anna K. Stone"],
        )
        self.assertEqual(
            [r["spelling"] for r in rows.values()],
            ["anne k stone"] * 2 + ["anna k stone"],
        )
        self.assertEqual(near_spellings(rows)["anne k stone"], [list(rows)[2]])

    def test_structured_names_remain_spelling_only(self):
        fields = field_index([("1", "Li Mei"), ("2", "LI  MEI"), ("3", " ")])
        self.assertTrue(fields["review_only"])
        self.assertEqual(fields["basis"], "spelling_only")
        self.assertEqual(
            fields["groups"]["li mei"],
            [
                {"row": 1, "source": "1", "span": [0, 6]},
                {"row": 2, "source": "2", "span": [0, 7]},
            ],
        )
        with self.assertRaises(ValueError):
            field_index([("", "Anne Jones")])


@unittest.skipUnless(find_spec("en_core_web_sm"), "optional English parser")
class GuardedReader(unittest.TestCase):
    def test_body_does_not_inherit_forwarded_header(self):
        docs = packet("From: Anne Stone <a@example.org>\nTo: Pat Lane\n\nStone spoke.")
        result = analyze(docs)
        self.assertEqual(result["decisions"]["0:6:16"]["basis"], "display")
        for key, d in result["decisions"].items():
            if result["mentions"][key]["surface"] == "stone":
                self.assertEqual(d["key"], "spelling:stone")
                self.assertFalse(d.get("options"))

    def test_no_singleton_name_in_review(self):
        texts = {"a": "Alice Morgan arrived.", "b": "Morgan spoke."}
        event = {"source": "b", "id": "b:7", "verb": [7, 12]}
        pair = {"left": event, "right": event, "veto": "embedded"}
        (overlay,) = with_attribution(
            [pair], texts, dict.fromkeys(texts, "origin"), identity=True
        )
        person = overlay["left"]["attribution"]["mentions"]["b:0:6"]
        self.assertEqual(person["identity"]["key"], "spelling:morgan")
        self.assertIsNone(person["person"])
        self.assertIsNone(person["review_link"]["via"])
        self.assertIn("a:0:12", overlay["left"]["attribution"]["mentions"])
        self.assertNotIn("attribution", event)

    def test_temporal_and_withdrawal_rebuild(self):
        docs = packet(
            "2024-01-01\nDirector Alice Morgan signed the plan.",
            "2024-01-03\nDirector Morgan spoke.",
            "2024-01-04\nDirector Ben Morgan approved the plan.",
        )
        before = analyze(docs, through=date(2024, 1, 3))
        self.assertEqual(before, analyze(docs, withdraw=["2"]))
        self.assertEqual(before["decisions"]["1:20:26"]["key"], "name:alice morgan")
        self.assertEqual(analyze(docs)["decisions"]["1:20:26"]["basis"], "unresolved")
        self.assertEqual(analyze(docs[::-1]), analyze(docs))

    def test_possessive_offsets(self):
        for suffix in ("'s", "’s"):
            docs = packet(f"Alice Morgan{suffix} report was published.")
            result = analyze(docs)
            self.assertEqual(result["mentions"]["0:0:12"]["surface"], "alice morgan")

    def test_variants_disappear_on_withdrawal(self):
        docs = packet("From: Stone, Anne K", "Cc: Anna K. Stone")
        self.assertTrue(analyze(docs)["decisions"]["0:6:19"]["possible_variants"])
        self.assertEqual(
            analyze(docs, withdraw=["1"])["decisions"]["0:6:19"]["possible_variants"],
            [],
        )
