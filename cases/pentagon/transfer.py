"""Test the original case-specific extractor with and without filename routing."""
import json
import sys
from pathlib import Path

from cases.extraction.extract import extract
from cases.extraction.read import DIGESTS


def transfer(pages):
    raw = {name + (".htm" if name in ("second", "dc", "release", "nara") else ".pdf"):
           " ".join(texts) for name, texts in pages.items()}
    return {"native": extract(raw),
            "aliases": {name: extract(dict.fromkeys(DIGESTS, text)) for name, text in raw.items()}}


if __name__ == "__main__":
    print(json.dumps(transfer(json.loads(Path(sys.argv[1]).read_text())), indent=2))
