"""Re-run OCR and exercise the same rules on edited copies in memory."""
import json
import sys
from pathlib import Path

from cases.challenger import assess

from .compare import graph, report
from .extract import extract
from .read import digest, read

CHECKS = [
    # file, substitution, query, expected answer after substitution
    ("v1ch5.htm", "McDonald retrieves", "McDonald does not retrieve",
     "written_go_received_ksc", "Unknown"),
    ("v1ch5.htm", "McDonald retrieves", "Smith retrieves",
     "written_go_received_ksc", "Unknown"),
    ("v5part2.htm", "None of that was discussed", "All of that was discussed",
     "dispute_relayed_on_call", "Unknown"),
    ("v5part2.htm", "call from Larry Mulloy", "call to Larry Mulloy",
     "authority_path", "Unknown"),
    ("v1ch4.htm", "28degrees", "48degrees", "cold_launch", "Unknown"),
    ("v5p941.jpg", "LAUNCH PROCEED", "LAUNCH NOT PROCEED", "basis_sufficient", "False"),
    ("v4p684a.jpg", "personally do not agree", "personally agree",
     "written_go_contested", "Unknown"),
]


def edit(texts, file, old, new):
    if texts[file].count(old) != 1:
        raise ValueError(f"expected one mutation site for {old!r} in {file}")
    return {**texts, file: texts[file].replace(old, new)}


def check(texts):
    baseline = assess(graph(extract(texts)))
    for file, old, new, query, expected in CHECKS:
        changed = assess(graph(extract(edit(texts, file, old, new))))
        if (baseline["findings"][query]["answer"] == expected
                or changed["findings"][query]["answer"] != expected):
            raise ValueError(f"unexpected mutation result for {query} in {file}")
    later = edit(texts, "v5part2.htm", "11:30 that evening", "11:45 that evening")
    if assess(graph(extract(later)))["timing"]["review_window_minutes"] != 555:
        raise ValueError("clock did not follow the contact time")
    for file in texts:
        if extract({file: ""}):
            raise ValueError(f"blank input supported a claim in {file}")


if __name__ == "__main__":
    texts = read(sys.argv[1])
    receipt = json.loads(Path("reports/challenger-extraction.json").read_text())
    for file, text in texts.items():
        if digest(text.encode()) != receipt["sources"][file]["text_sha256"]:
            raise ValueError(f"different normalized text in {file}")
    hits = extract(texts)
    if hits != receipt["hits"]:
        raise ValueError("extracted observations or offsets differ")
    if json.loads(json.dumps(report(hits))) != json.loads(Path("reports/challenger-score.json").read_text()):
        raise ValueError("benchmark results differ")
    check(texts)
    print("Verified sources, normalized text, evidence spans, scores and eight mutations.")
