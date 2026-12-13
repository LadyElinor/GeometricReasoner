import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cases.challenger import assess
from cases.extraction.compare import graph, report
from cases.extraction.extract import extract
from cases.extraction.read import DIGESTS, read

REPORTS = Path(__file__).resolve().parents[1] / "reports"


class Extraction(unittest.TestCase):
    def test_frozen_results(self):
        hits = json.loads((REPORTS / "challenger-extraction.json").read_text())["hits"]
        results = report(hits)
        self.assertEqual(json.loads(json.dumps(results)),
                         json.loads((REPORTS / "challenger-score.json").read_text()))
        self.assertEqual(results["original"]["signed_edges"]["missed"],
                         [("boisjoly", "four_manager_poll")])
        self.assertEqual(results["corrected"]["signed_edges"]["extra"],
                         [("boisjoly", "initial_hold")])
        self.assertEqual(results["without_interpretations"]["full"]["differences"]
                         ["launch_acceptable"][1], ["Unknown", "Unknown"])

    def test_no_evidence(self):
        self.assertFalse(extract(dict.fromkeys(DIGESTS, "")))
        self.assertIsNone(report([])["corrected"]["signed_edges"]["precision"])

    def test_source_hash(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / next(iter(DIGESTS))).write_text("changed")
            with self.assertRaisesRegex(ValueError, "source changed"):
                read(tmp)

    def test_chart(self):
        source = "O-ring temp must be >= 49°F at launch"
        hits = extract({"v5p940.jpg": source}, interpret=False)
        self.assertEqual(graph(hits)["chart"], {"facts": ["initial_hold"], "boundary_F": 49})
        self.assertEqual(hits[0]["spans"], [["v5p940.jpg", 0, len(source)]])
        self.assertEqual(extract({"v5p940.jpg": source.replace("must", "may")}), [])

    def test_withdrawal_keeps_other_witness(self):
        hits = json.loads((REPORTS / "challenger-extraction.json").read_text())["hits"]
        partial = [h for h in hits if h["key"] not in ("call", "estimate_F")
                   and h["record"] != "narrative"]
        result = assess(graph(partial))
        self.assertIsNone(result["timing"]["review_window_minutes"])
        for key in ("cold_launch", "written_go_received_ksc"):
            self.assertEqual(result["findings"][key]["status"], "Unknown")
        self.assertEqual(result["findings"]["written_go_issued"]["status"], "Supported")

    def test_ambiguous_field(self):
        hit = {"record": "chart", "key": "boundary_F", "value": 49}
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            graph([hit, {**hit, "value": 50}])
