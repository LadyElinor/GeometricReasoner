import json
import unittest
import xml.etree.ElementTree as ET
from hashlib import sha256

from discovery.transfer.benchmark import FROZEN, REPORT
from discovery.transfer.scoring import archive_scores, joint, proximity
from discovery.transfer.sources import HERE, LOCK, paragraph, plain


class EvidenceChannels(unittest.TestCase):
    def test_removing_editorial_data_does_not_change_text(self):
        xml = ('<div><head>Editor</head><p>Meet <persName corresp="#a">Ann '
               'Lee</persName>.<note>Later commentary</note></p><closer><signed>'
               '<persName corresp="#b"><hi>Ben</hi></persName></signed></closer></div>')
        text, labels = plain(ET.fromstring(xml))
        self.assertEqual(text, "Meet Ann Lee.\nBen")
        self.assertEqual([text[slice(*label["span"])] for label in labels], ["Ann Lee", "Ben"])
        self.assertEqual([label["signed"] for label in labels], [False, True])
        self.assertEqual(plain(ET.fromstring(xml.replace("#a", "#x")))[0], text)
        self.assertEqual(plain(ET.fromstring("<div><p>Meet Ann Lee.</p><p>Ben</p></div>"))[0], text)

    def test_direction_and_unknown(self):
        data = ('" Out\nYes B-RightSpeaker\n" Out\nLee B-Speaker\n" Out\n'
                'No B-LeftSpeaker\n" Out\n" Out\nWhy B-Unknown\n" Out')
        text, qs = paragraph(data)
        self.assertEqual([q["speaker"] for q in qs], [[8, 11], [8, 11], None])
        self.assertEqual([text[slice(*q["content"])] for q in qs], ["Yes", "No", "Why"])
        self.assertEqual(paragraph(data.replace("B-RightSpeaker", "Out"))[0], text)
        with self.assertRaises(ValueError):
            paragraph("Yes I-Speaker")

    def test_joint_requires_both_endpoints(self):
        labels = {"a": [{"content": [1, 5], "speaker": [7, 10], "tag": "RightSpeaker"},
                        {"content": [12, 14], "speaker": None, "tag": "Unknown"}], "b": []}
        wrong = {("a", 1, 5, 9, 10), ("a", 12, 14, 7, 10), ("b", 1, 3, 4, 8)}
        result = joint([{"id": k} for k in labels], labels, wrong)
        self.assertEqual(result["joint"]["correct"], 0)
        self.assertEqual(result["joint"]["wrong"], 3)
        self.assertEqual(result["joint"]["missed"], 1)
        self.assertEqual(result["attributed_despite_unknown"], 1)
        self.assertEqual(result["predictions_in_empty_paragraphs"], 1)
        self.assertEqual(result["wrong_speaker_at_exact_quote"], 1)
        self.assertEqual(list(proximity("a", '" test " Lee', [(0, 8)], [(2, 6), (9, 12)])),
                         [("a", 2, 6, 9, 12)])

    def test_changed_wording_and_false_merges(self):
        records = [{"id": s, "text": t} for s, t in zip("abc", ("A Lee", "Lee", "B Lee"), strict=True)]
        gold, mentions = {}, {}
        for row in records:
            s, n = row["id"], len(row["text"])
            gold[s] = [{"span": [0, n], "person": "#b" if s == "c" else "#a", "signed": False}]
            mentions[f"{s}:0:{n}"] = {"person": "lee"}
        counts = archive_scores(records, gold, {"mentions": mentions, "signatures": []}, {})
        self.assertEqual(counts["pairs"]["all"]["resolved"]["wrong"], 2)
        self.assertEqual(counts["pairs"]["changed_wording"]["exact"]["missed"], 1)

    def test_frozen_and_recount(self):
        result = json.loads(REPORT.read_text())
        self.assertEqual(result["reference"], json.loads(LOCK.read_text()))
        self.assertEqual(FROZEN, result["frozen"])
        for name, expected in FROZEN.items():
            self.assertEqual(sha256((HERE.parent / name).read_bytes()).hexdigest(), expected)
        self.assertTrue(result["archive"]["withdrawal_verified"])
        self.assertTrue(result["archive"]["reversed_restoration_verified"])
        for method in ("proximity", "reader"):
            item = result["quotes"][method]
            totals = item["joint"]
            self.assertEqual(totals["gold"], result["reference"]["news"]["linked"])
            self.assertEqual(totals["correct"] + totals["wrong"], totals["predicted"])
            self.assertEqual(item["unmatched_quote_span"] + item["wrong_speaker_at_exact_quote"],
                             totals["missed"])


class FollowupReceipts(unittest.TestCase):
    def test_totals_and_sensitivity(self):
        r = json.loads(REPORT.with_name("participants.json").read_text())
        self.assertEqual(r["energy_lock"], json.loads((HERE / "energy.json").read_text()))
        for case in ("energy", "exposed_panama"):
            self.assertTrue(r[case]["withdrawal_verified"])
            self.assertTrue(r[case]["restoration_verified"])
            for snapshot in ("early", "full"):
                for group in r[case][snapshot]["pairs"].values():
                    self.assertEqual(len({v["gold"] for v in group.values()}), 1)
                    for scores in group.values():
                        self.assertEqual(scores["gold"], scores["correct"] + scores["missed"])
                        self.assertEqual(scores["predicted"], scores["correct"] + scores["wrong"])
        audit = json.loads(REPORT.with_name("concentration.json").read_text())
        by_person = audit["correct_by_person"]
        pair = r["energy"]["full"]["pairs"]["all"]
        for method in ("previous", "candidate"):
            self.assertEqual(pair[method]["correct"], sum(v[method] for v in by_person.values()))
            self.assertEqual(pair[method]["wrong"], len(audit["wrong_pairs"][method]))
        self.assertEqual(pair["candidate"]["gold"], sum(v["gold"] for v in by_person.values()))
