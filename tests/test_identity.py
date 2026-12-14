import json
import unittest
from datetime import date
from importlib.util import find_spec
from pathlib import Path

from discovery.identity import SIGNALS, analyze, comparison, dateline, decide, position
from discovery.transfer.individual import outcomes, summary

ROOT = Path(__file__).resolve().parents[1]


def item(source, name, title="", neighbors=(), terms=()):
    text = f"{title} {name}"
    return {"source": source, "surface": name.casefold(), "full": " " in name,
            "baseline": ("name:" if " " in name else "spelling:") + name.casefold(),
            "position": position(text, len(title)+1, len(text)),
            "terms": {t: [0, 1] for t in terms},
            "neighbors": {n: source + n for n in neighbors}}


class Identity(unittest.TestCase):
    def test_title_unit_and_strict_abstention(self):
        entries = {"a": item("a", "Ann Stone", "Director of Finance"),
                   "b": item("b", "Mark Stone", "Director of Planning"),
                   "x": item("x", "Stone", "Director of Finance")}
        dates = dict.fromkeys(entries)
        self.assertEqual(decide(entries, dates)["x"]["key"], "name:ann stone")
        tied = decide(entries, dates, set(SIGNALS) - {"position"})
        self.assertEqual(tied["x"]["basis"], "unresolved")
        entries["x"] = item("x", "Stone", "Director of Housing")
        self.assertEqual(decide(entries, dates)["x"]["basis"], "unresolved")

    def test_network_and_topic_combine_without_repeated_votes(self):
        entries = {"a": item("a", "Ann Stone", neighbors=["lee", "kim"], terms=["budget"]),
                   "b": item("b", "Mark Stone", neighbors=["shaw"], terms=["river"]),
                   "x": item("x", "Stone", neighbors=["lee", "kim"], terms=["budget"])}
        dates = dict.fromkeys(entries)
        decision = decide(entries, dates)["x"]
        self.assertEqual(decision["key"], "name:ann stone")
        self.assertEqual(len(decision["options"][0]["cues"]["neighbors"]), 2)
        for cue in ["participants", "document"]:
            self.assertEqual(decide(entries, dates, set(SIGNALS)-{cue})["x"]["basis"], "unresolved")
        entries["repeat"] = entries["a"]
        self.assertEqual(decide(entries, dates)["x"], decision)

    def test_no_transitive_shortcut(self):
        entries = {k: item(k, "Stone", title) for k, title in
                   (("a", "Director"), ("b", "Chair"), ("x", ""))}
        entries.update({"c": item("c", "Ann Stone", "Director"),
                        "d": item("d", "Mark Stone", "Chair")})
        decisions = decide(entries, dict.fromkeys(entries))
        for person in ("a", "b"):
            self.assertEqual(comparison(entries, decisions, person, "x"), "spelling_only")
        self.assertIsNone(comparison(entries, decisions, "a", "b"))

    def test_time_alone_does_not_select_among_two_names(self):
        entries = {"a": item("a", "Ann Stone"), "b": item("b", "Mark Stone"),
                   "x": item("x", "Stone")}
        dates = {"a": dateline("March 2, 2000"), "b": dateline("1 March 2020"),
                 "x": dateline("2020-03-02")}
        self.assertEqual(decide(entries, dates)["x"]["basis"], "unresolved")
        self.assertIsNone(dateline("2024-02-31"))
        self.assertIsNone(dateline("2020-01-01 or 2021-02-02"))

    def test_macro_includes_missed_people_and_false_endpoints(self):
        def label(k):
            return {"span": [0, 1], "person": k}
        truth = {k: [label(person)] for k, person in zip("abcdef", "AAABBC", strict=True)}
        keys = {k + ":0:1": "shared" for k in "abcf"}
        persons, wrong = outcomes(truth, keys)
        result = summary(persons, wrong)
        self.assertEqual(result["eligible"], 2)
        self.assertEqual(result["wrong"], 3)
        self.assertEqual(result["wrong_singleton_ends"], 3)
        self.assertAlmostEqual(result["macro_f1"], 1/3)
        self.assertEqual(result["macro_recall"], 0.5)
        self.assertEqual(persons["B"]["gold"], 1)


@unittest.skipUnless(find_spec("en_core_web_sm"), "optional English parser")
class TemporalReview(unittest.TestCase):
    def test_time_witness_and_rebuild(self):
        docs = json.loads((ROOT / "examples/identity.json").read_text())
        graph = analyze(docs)
        key = "c:20:26"
        link = graph["decisions"][key]
        self.assertEqual(link["key"], "name:ben morgan")
        self.assertEqual(link["options"][0]["cues"]["days"], 4)
        earlier = decide(graph["mentions"], graph["dates"], set(SIGNALS) - {"time"})
        self.assertEqual(earlier[key]["basis"], "unresolved")
        self.assertEqual(analyze(docs[::-1]), graph)
        self.assertEqual(analyze(docs, withdraw=["b"]), analyze([docs[0], docs[2]]))
        unknown = {"id": "u", "origin": "u", "text": "Pat Morgan spoke."}
        self.assertEqual(analyze([*docs, unknown], through=date(2024, 5, 2)), analyze(docs[:2]))
        self.assertEqual(graph["dates"]["c"]["span"], [0, 10])
        self.assertTrue(graph["review_only"])

    def test_review_includes_both_possible_people(self):
        from discovery.review.attribution import with_attribution
        records = json.loads((ROOT / "examples/identity.json").read_text())
        texts = {r["id"]: r["text"] for r in records}
        origins = {r["id"]: r["origin"] for r in records}
        event = {"id": "c:27", "source": "c", "verb": [27, 32]}
        pair = {"left": event, "right": event, "veto": "modal"}
        overlay, = with_attribution([pair], texts, origins, identity=True)
        self.assertNotIn("attribution", event)
        self.assertEqual(overlay["veto"], "modal")
        people = overlay["left"]["attribution"]["mentions"]
        decision = people["c:20:26"]["identity"]
        self.assertEqual(decision["key"], "name:ben morgan")
        self.assertEqual({people[o["via"]]["source"] for o in decision["options"]}, {"a", "b"})


class IndependentReceipts(unittest.TestCase):
    def test_saved_scores_recount_individuals(self):
        from hashlib import sha256

        from discovery.transfer.identity_eval import HERE, LOCKS, OUT, SOURCES
        for path, expected in LOCKS.items():
            self.assertEqual(sha256((HERE.parent / path).read_bytes()).hexdigest(), expected)
        for case, inputs in SOURCES.items():
            r = json.loads((OUT / f"{case}.json").read_text())
            self.assertEqual(r["inputs"], inputs)
            self.assertEqual(r["code"], LOCKS)
            self.assertTrue(r["withdrawal_verified"] and r["restoration_verified"])
            for arm in ("previous", "detection", "context", "combined"):
                rows = {k: v[arm] for k, v in r["people"].items()}
                total = sum(v["wrong"] for v in rows.values())
                self.assertEqual(total % 2, 0)
                self.assertEqual(summary(rows, total // 2), r["scores"][arm])
                for x in rows.values():
                    if x["gold"]:
                        self.assertAlmostEqual(x["f1"], 2*x["correct"] /
                                               (x["gold"] + x["correct"] + x["wrong"]))
                    else:
                        self.assertIsNone(x["f1"])

    def test_reference_collision_preserves_both_ids(self):
        from discovery.transfer.label_audit import collisions
        records = [{"id": "d", "text": "Alex Lee met Alex Lee."}]
        gold = {"d": [{"span": [0, 8], "person": "#1"}, {"span": [13, 21], "person": "#2"}]}
        self.assertEqual(set(collisions(records, gold)["alex lee"]), {"#1", "#2"})
