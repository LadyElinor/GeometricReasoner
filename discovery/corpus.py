"""Materialize a packet using document boundaries and no relation labels."""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

from .induce import digest


def normalize(path, spec):
    if path.suffix == ".pdf":
        text = subprocess.check_output(["pdftotext", path, "-"]).decode()
        text = re.sub(r"(?<=[a-z])-\s*\n(?=[a-z])", "", text)
    else:
        text = path.read_text()
        start, end = spec["body"]
        text = text[text.index(start):]
        text = html.unescape(re.sub(r"<[^>]+>", " ", text[:text.index(end)]))
    return " ".join(text.split())


def prepare(manifest, cache):
    cache.mkdir(exist_ok=True, parents=True)
    records = []
    for spec in manifest:
        path = cache / spec["file"]
        if not path.exists():
            data = subprocess.check_output(["curl", "--fail", "--location", "--silent",
                                            "--show-error", "--retry", "2", spec["url"]])
            path.write_bytes(data)
        text = normalize(path, spec)
        if digest(text) != spec["sha256"]:
            raise ValueError(f"normalized source changed: {path}")
        records.append({"id": spec["id"], "origin": spec["origin"], "text": text})
    return records


if __name__ == "__main__":
    print(json.dumps(prepare(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))))
