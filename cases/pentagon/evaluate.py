"""Compare after extraction, keeping primary and retry runs separate."""
import json
import sys
from pathlib import Path

from .controls import controls
from .corpus import ROOT, URLS, fingerprints, sha
from .extract import observations, retry_series
from .reason import reason, withdraw
from .transfer import transfer

REFERENCE_SHA = "e5e02798b4682d3a7cf303b6601a3d954ed85f6592efd92834110477b4c5e1cc"
RECEIPT = ROOT.parents[1] / "reports" / "pentagon.json"


def reference():
    raw = (ROOT / "reference.json").read_bytes()
    if sha(raw) != REFERENCE_SHA:
        raise ValueError("reference changed")
    return [{"role": r, "predicate": k, "value": v}
            for r, fields in json.loads(raw).items() for k, v in fields.items()]


def score(expected, actual):
    def keys(hits):
        return {(h["role"], h["predicate"], json.dumps(h["value"])) for h in hits}

    def display(rows):
        return [[r, k, json.loads(v)] for r, k, v in sorted(rows)]

    gold, found = keys(expected), keys(actual)
    return {"matched": len(gold & found), "expected": len(gold), "predicted": len(found),
            "missed": display(gold - found), "extra": display(found - gold)}


def evaluate(folder):
    pages = json.loads((folder / "pages.json").read_text())
    baseline = transfer(pages)
    primary = observations(pages)
    revised, audit = retry_series(pages, folder)
    hits = observations(revised)
    expected = reference()
    gold, run = reason(expected), reason(hits)
    withdrawals = withdraw(hits)
    return {"targets_sha256": REFERENCE_SHA, "sources": URLS, "normalized_sha256": fingerprints(pages),
            "page_counts": {k: len(v) for k, v in pages.items()},
            "unchanged_challenger": baseline,
            "primary": {"score": score(expected, primary), "days": reason(primary)["days"],
                        "superseded_page": [h for h in primary if h["source"] == audit.get("source")
                                            and h["page"] == audit.get("page")]},
            "retry": audit, "score": score(expected, hits), "observations": hits,
            "controls": controls(revised), "reasoning": run, "withdrawals": withdrawals,
            "matches_reference": {"answers": gold["answers"] == run["answers"],
                                  "timing": gold["days"] == run["days"],
                                  "withdrawals": withdrawals == withdraw(expected)}}


if __name__ == "__main__":
    result = evaluate(Path(sys.argv[1]))
    if "--check" in sys.argv:
        if result != json.loads(RECEIPT.read_text()):
            raise ValueError("receipt differs, compare the source and text hashes first")
        print("Reproduced primary and retry scores, source spans, findings and withdrawals.")
    else:
        print(json.dumps(result, indent=2))
