"""Inspect a saved graph against the frozen normalized sources and offsets."""
import json
import sys
from pathlib import Path

from ..audit import audit, projected
from .evaluate import alignment, validate


def trace(graph, docs):
    validate(graph, docs)
    labels, _ = alignment(graph, {r["id"]: r["text"] for r in docs})
    ids = {r["event"]: k for k, r in labels.items() if "event" in r}
    yield audit(graph)
    for item in projected(graph, ids):
        yield {"anchor": ids[item["id"]], **item}


if __name__ == "__main__":
    for entry in trace(json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[1]).read_text())):
        print(json.dumps(entry, separators=(",", ":")))
