"""Rebuild historical evidence before running the optional similarity audit."""

import argparse
import gc
import json
from pathlib import Path

from cases.extraction.read import read

from ..context import construct
from ..induce import digest, parse_text
from .experiment import HERE, evaluate
from .reader import blocked_examples, retrieve

REPORT = HERE.parents[1] / "reports" / "similarity.json"


def packets(nasa, papers, nixon):
    # Neither archive supplies a full source-dependence map. Treat the documents
    # within each packet as one origin rather than presuming independence.
    pages = json.loads((papers / "pages.json").read_text())
    for name, texts in (("challenger", read(nasa)),
                        ("pentagon", {k: " ".join(v) for k, v in pages.items()})):
        yield name, list(texts), [{"id": f"d{i}", "origin": "archive", "text": text}
                                  for i, text in enumerate(texts.values(), 1)]
    records = json.loads(nixon.read_text())
    sources = json.loads((HERE.parent / "nixon" / "sources.json").read_text())
    if [(r["id"], r["origin"], digest(r["text"])) for r in records] != [
            (s["id"], s["origin"], s["sha256"]) for s in sources]:
        raise ValueError("wrong Nixon packet")
    yield "nixon", [s["file"] for s in sources], records


def fingerprint(graph):
    return digest(json.dumps(graph, sort_keys=True, separators=(",", ":")))


def audit(graph, source_names, methods):
    before = fingerprint(graph)
    result = {"source_files": dict(zip(graph["sources"], source_names, strict=True)),
              "sources": graph["sources"], "events": len(graph["events"])}
    for size, (lookup, delta) in methods.items():
        report = retrieve(graph, lookup, delta)
        result[size] = {k: report[k] for k in ("pairs", "decisions", "review")}
        result[size]["blocked_examples"] = blocked_examples(graph, lookup)
        if fingerprint(graph) != before:
            raise ValueError("retrieval changed the evidence graph")
    result["unchanged"] = True
    return result


def rounded(value):
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return value


def run(nasa, papers, nixon):
    report = {"controls_sha256": digest((HERE / "controls.json").read_text()),
              "models": {}, "cases": {}}
    methods = {}
    for size in ("md", "lg"):
        report["models"][size], lookup, delta = evaluate(size)
        methods[size] = lookup, delta
    for case, names, records in packets(nasa, papers, nixon):
        report["cases"][case] = audit(construct(records), names, methods)
        parse_text.cache_clear()
        gc.collect()
    return rounded(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ("nasa", "papers", "nixon"):
        parser.add_argument(param, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.nasa, args.papers, args.nixon)
    if args.check:
        if result != json.loads(REPORT.read_text()):
            raise ValueError("similarity report differs")
        print("Verified protected fits, test controls and three historical replays.")
    else:
        print(json.dumps(result, indent=2))
