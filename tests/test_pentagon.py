import json
import unittest

from cases.pentagon.evaluate import RECEIPT, reference, score
from cases.pentagon.extract import observations
from cases.pentagon.reason import reason, timeline, withdraw
from cases.pentagon.transfer import transfer


class Pentagon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads(RECEIPT.read_text())
        cls.hits = cls.receipt["observations"]

    def test_receipt(self):
        self.assertEqual(score(reference(), self.hits), self.receipt["score"])
        self.assertEqual(self.receipt["score"]["matched"], 40)
        self.assertEqual(reason(self.hits), self.receipt["reasoning"])
        self.assertEqual(withdraw(self.hits), self.receipt["withdrawals"])
        self.assertEqual(withdraw(reference()), withdraw(self.hits))

    def test_original_read_conflict_is_preserved(self):
        prior = [h for h in self.hits if not (h["source"] == "usbrief" and h["page"] == 3)]
        prior += self.receipt["primary"]["superseded_page"]
        self.assertEqual(score(reference(), prior)["matched"], 39)
        self.assertIsNone(timeline(prior)["publication_to_decision"])
        self.assertEqual(timeline(self.hits)["publication_to_decision"], 17)

    def test_date_and_direction(self):
        def parse(action):
            body = f"Argued June 1, 1971 Decided June 9, 1971 PER CURIAM: case be {action}"
            return observations({"second": [body]})
        self.assertEqual(parse("remanded")[0]["value"], "1971-06-09")
        self.assertEqual(parse("affirmed"), [])

    def test_speaker_boundary(self):
        sentence = "The Government had not met that burden. We agree."
        self.assertFalse(observations({"court": [sentence, "So ordered. " + sentence]}))
        self.assertEqual(observations({"court": ["", sentence]})[0]["role"], "per_curiam")
        control = transfer({"court": ["", sentence]})
        self.assertEqual(control["aliases"]["court.pdf"], [])
        self.assertEqual(observations({}), [])

    def test_changing_one_remedy_spares_the_other(self):
        retained = [h for h in self.hits if h["predicate"] != "remands_times"]
        answers = reason(retained)["answers"]
        self.assertEqual(answers["times_result"], "Unknown")
        self.assertEqual(answers["post_result"], "True")
        self.assertEqual(answers["stay_vacatur"], "True")

    def test_no_vote_by_repetition(self):
        rest = [h for h in self.hits if h["role"] != "per_curiam"]
        white = [h for h in rest if h["role"] == "white"]
        answers = reason(rest + white * 3)["answers"]
        self.assertEqual(answers["post_result"], "Unknown")
        self.assertEqual(answers["white_forecast"], "True")
        self.assertEqual(answers["actual_harm"], "Unknown")

    def test_withdrawals(self):
        result = self.receipt["withdrawals"]
        self.assertEqual(result["lower"]["post_result"], "True")
        self.assertEqual(result["lower"]["post_path"], "Unknown")
        self.assertEqual(result["all_courts"]["government_forecast"], "True")
        self.assertEqual(result["all_courts"]["times_result"], "Unknown")
        self.assertEqual(set(result["all_records"].values()), {"Unknown"})

    def test_reopening(self):
        without = self.receipt["withdrawals"]["archive"]
        after = self.receipt["reasoning"]["answers"]
        self.assertEqual(without["comparison_reopened"], "Unknown")
        self.assertEqual(after["comparison_reopened"], "True")
        self.assertEqual(after["actual_harm"], without["actual_harm"])
        self.assertEqual(after["actual_harm"], "Unknown")
        for change in ("verified_injury", "verified_absence"):
            # Synthetic control. Only a separate outcome observation can resolve it.
            item = {"role": "outcome", "predicate": change, "value": True}
            expected = "True" if change == "verified_injury" else "False"
            self.assertEqual(reason([*self.hits, item])["answers"]["actual_harm"], expected)
