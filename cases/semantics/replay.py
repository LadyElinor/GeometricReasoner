"""Compare a single semantic solver with both prior case-specific replays."""
import argparse
import json
from pathlib import Path

from geometric_reasoner import semantic

from ..challenger import replay
from ..extraction.read import read
from ..pentagon.extract import retry_series
from ..pentagon.reason import CLASSES
from .adapters import court, flight
from .readers import engineering, legal

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports" / "semantics.json"


def packets():
    nasa = json.loads((ROOT / "reports/challenger-extraction.json").read_text())
    legal_case = json.loads((ROOT / "reports/pentagon.json").read_text())
    return flight(nasa["hits"]), court(legal_case["observations"])


def compare(challenger, papers):
    original = json.loads((ROOT / "reports/pentagon.json").read_text())
    groups = {**CLASSES, "all_courts": CLASSES["lower"] | CLASSES["supreme"],
              "per_curiam_only": {"per_curiam"}, "all_records": set().union(*CLASSES.values())}
    arms = {"full": [], **groups}
    targets = {"full": original["reasoning"]["answers"], **original["withdrawals"]}
    results = {}
    for label, roles in arms.items():
        got = semantic(papers, omit_roles=roles)["findings"]
        differences = {k: [v, got[k]["answer"]] for k, v in targets[label].items()
                       if v != got[k]["answer"]}
        results[label] = {"checked": len(targets[label]), "differences": differences}
    flights = {}
    for label, run in replay()["runs"].items():
        exclude = {r["role"] for r in challenger["records"]} - set(run["records"])
        current = semantic(challenger, omit_roles=exclude)
        differences = {}
        for k, old in run["findings"].items():
            for field in ("answer", "status"):
                new = current["findings"][k][field]
                if old[field] != new:
                    differences[k + "." + field] = [old[field], new]
        flights[label] = {"checked": len(run["findings"]), "differences": differences,
                          "minutes_match": current["windows"]["review"]["elapsed"]
                          == run["timing"]["review_window_minutes"]}
    return {"challenger": flights, "papers": results}


def controls(texts, pages):
    # These are edits of source passages in memory, not additional historical evidence.
    out = []

    def probe(label, file, page, old, new, expected):
        data = pages if page else texts
        text = data[file][page - 1] if page else data[file]
        if text.count(old) != 1:
            raise ValueError(f"ambiguous control: {old}")
        changed = text.replace(old, new)
        if page:
            group = list(data[file])
            group[page - 1] = changed
            packet = court(legal({**data, file: group}))
        else:
            packet = flight(engineering({**data, file: changed}))
        findings = semantic(packet)["findings"]
        actual = {k: findings[k]["answer"] for k in expected}
        out.append({"change": label, "expected": expected, "actual": actual,
                    "pass": actual == expected})

    for word, first, second in [("concur", "True", "True"), ("disagree", "Unknown", "Unknown")]:
        probe("agreement → " + word, "court", 2, "that burden. We agree.", f"that burden. We {word}.",
              {"times_result": first, "post_result": second})
    for word, expected in [("accordingly affirmed", "True"), ("upheld", "True"),
                           ("therefore reversed", "Unknown")]:
        probe("affirmance → " + word, "court", 2, "is therefore affirmed", "is " + word,
              {"times_result": "True", "post_result": expected})
    probe("reversal removed", "court", 2, "Second Circuit is reversed", "Second Circuit is affirmed",
          {"times_result": "Unknown", "post_result": "True"})
    for replacement, answer in [("McDonald received", "True"), ("McDonald did not retrieve", "False"),
                                ("Smith retrieves", "Unknown")]:
        probe(replacement, "v1ch5.htm", None, "McDonald retrieves", replacement,
              {"written_go_received_ksc": answer, "written_go_issued": "True"})
    for replacement, answer in [("I personally disagree", "True"), ("I personally agree", "Unknown")]:
        probe(replacement, "v4p684a.jpg", None, "I personally do not agree", replacement,
              {"written_go_contested": answer})
    for replacement, answer in [("That was not raised", "False"), ("All of that was discussed", "True")]:
        probe(replacement, "v5part2.htm", None, "None of that was discussed", replacement,
              {"dispute_relayed_on_call": answer, "authority_path": "True"})
    return out


def run(nasa_dir, pdf_dir):
    texts = read(nasa_dir)
    pages = json.loads((pdf_dir / "pages.json").read_text())
    revised, retry = retry_series(pages, pdf_dir)
    challenger, papers = flight(engineering(texts)), court(legal(revised))
    result = compare(challenger, papers)
    for name, packet, selected in [
        ("challenger", challenger, ["launch_acceptable", "cold_launch", "authority_path", "written_go_contested"]),
        ("papers", papers, ["times_result", "post_result", "actual_harm", "comparison_reopened", "remand_contested"]),
    ]:
        current = semantic(packet)
        result[name + "_proofs"] = {k: current["findings"][k] for k in selected}
        result[name + "_windows"] = current["windows"]
        result[name + "_follow_up"] = current["follow_up"]
    result["prior_publication_window"] = semantic(court(legal(pages)))["windows"]["publication"]
    result["retry"] = retry
    result["controls"] = controls(texts, revised)
    result["offline_matches"] = compare(*packets()) == {k: result[k] for k in ("challenger", "papers")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nasa", type=Path)
    parser.add_argument("papers", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run(args.nasa, args.papers)
    if args.check:
        if report != json.loads(REPORT.read_text()):
            raise ValueError("semantic replay differs from the committed report")
        print("Reproduced both case comparisons, proof paths, clocks and text controls.")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
