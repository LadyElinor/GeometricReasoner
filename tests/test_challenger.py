import unittest
from copy import deepcopy
from datetime import datetime

from cases.challenger import RECORDS, assess, replay


class Challenger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = replay()
        cls.full = cls.report["runs"]["full"]

    def test_conflict_inheritance(self):
        findings = self.full["findings"]
        self.assertEqual(findings["basis_sufficient"]["status"], "Conflict")
        self.assertEqual(findings["launch_acceptable"]["status"], "Conditional")
        self.assertEqual(findings["written_go_issued"]["status"], "Supported")
        signed = assess({"signed": RECORDS["signed"]})["findings"]
        self.assertEqual(signed["launch_acceptable"]["status"], "Supported")
        self.assertEqual(signed["written_go_received_ksc"]["status"], "Unknown")
        self.assertEqual(signed["launched"]["status"], "Unknown")

    def test_withdrawals(self):
        surviving = self.report["survives"]
        self.assertIn("authority_path", surviving["without_review"])
        self.assertNotIn("authority_path", surviving["without_packet_four"])
        self.assertIn("launch_acceptable", surviving["without_packet_four"])
        self.assertNotIn("cold_launch", surviving["without_review"])
        self.assertEqual(surviving["without_archive"], [])

    def test_reopen(self):
        change = self.report["reopening"]
        self.assertFalse(change["acceptability_changed"])
        self.assertEqual(change["changed"]["four_manager_poll_with_dissent"],
                         ["Unknown", "Supported"])
        self.assertEqual(self.full["findings"]["dispute_relayed_on_call"]["answer"], "False")

    def test_timing(self):
        self.assertEqual(self.full["timing"]["review_window_minutes"], 570)
        self.assertEqual(self.full["timing"]["halt_before_commit"], "Unknown")
        # Synthetic deadline, strictly a boundary test.
        limit = datetime.fromisoformat("1986-01-28T09:00-05:00")
        for delay, fits in [(570, True), (571, False)]:
            timing = assess(RECORDS, delay, commit=limit)["timing"]
            self.assertIs(timing["fits_review_window"], fits)
            self.assertIs(timing["halt_before_commit"], fits)
        remaining = {k: v for k, v in RECORDS.items() if k != "aldrich"}
        self.assertEqual(assess(remaining, 0, commit=limit)["timing"]["halt_before_commit"],
                         "Unknown")

    def test_temperature_upper_bound(self):
        self.assertTrue(self.full["residual"].startswith("Open"))
        records = deepcopy(RECORDS)
        records["thermal"]["estimate_F"] = 48
        result = assess(records)
        self.assertEqual(result["findings"]["cold_launch"]["status"], "Unknown")
        self.assertEqual(result["residual"], "Unknown")
