"""Strip editorial data into separate text and reference channels."""

import argparse
import json
import xml.etree.ElementTree as ET
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).parent
LOCK = HERE / "reference.json"
FRUS = "9461db9494ae348c72c2d30e34f42837ff38dd55616556681f462d431b4b07e9"
DIRECT = "9648a6e273cbf5e09cec57f567a3f0aa6cdeb15ec9877274f4b11eebf87baa92"


def checksum(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"source changed: {path}")
    return data


def plain(document):
    """Keep paragraph structure and inline spelling independent of person markup."""
    raw, marks = [], []
    blocks = {"p", "item", "head", "dateline", "lb", "salute", "signed", "row", "cell"}

    def visit(node, signed=False):
        tag = node.tag.split("}")[-1]
        if tag in ("note", "pb") or (tag == "head" and node in document):
            return
        if tag in blocks:
            raw.append("\0")
        start = len(raw)
        raw.extend(node.text or "")
        for child in node:
            visit(child, signed or tag == "signed")
            raw.extend(child.tail or "")
        if tag == "persName":
            marks.append((start, len(raw), node.get("corresp"), signed))
        if tag in blocks:
            raw.append("\0")

    visit(document)
    result, offsets = [], {}
    gap = ""
    for i, c in enumerate(raw):
        if c.isspace() or c == "\0":
            gap = "\n" if c == "\0" or gap == "\n" else " "
        else:
            if gap and result:
                result.append(gap)
            gap = ""
            offsets[i] = len(result)
            result.append(c)
    people = []
    for a, b, ref, signed in marks:
        indexes = [offsets[i] for i in range(a, b) if i in offsets]
        if indexes:
            unique = ref if ref and len(ref.split()) == 1 and ref.startswith("#") else None
            people.append({"span": [indexes[0], indexes[-1]+1], "person": unique, "signed": signed})
    return "".join(result), people


def archive(path):
    root = ET.fromstring(checked(path, FRUS))
    records, gold = [], {}
    docs = root.findall('.//{*}div[@type="document"]')[:95]
    if [int(d.get("n")) for d in docs] != list(range(1, 96)):
        raise ValueError("document order changed")
    for i, d in enumerate(docs, 1):
        if d.get("subtype") == "editorial-note":
            continue
        text, people = plain(d)
        source = f"d{i:03}"
        records.append({"id": source, "origin": "archive", "text": text})
        gold[source] = people
    return records, gold


def paragraph(block):
    # Restore one space per token boundary without using any labels.
    words, chunks = [], []
    pos = 0
    for line in block.splitlines():
        word, tag = line.rsplit(" ", 1)
        words.append(word)
        end = pos + len(word)
        if tag.startswith("B-"):
            chunks.append([tag[2:], pos, end])
        elif tag.startswith("I-"):
            if not chunks or chunks[-1][0] != tag[2:] or chunks[-1][2] != pos - 1:
                raise ValueError("broken annotation")
            chunks[-1][2] = end
        elif tag != "Out":
            raise ValueError("unexpected tag")
        pos = end + 1
    speakers = [(a, b) for k, a, b in chunks if k == "Speaker"]
    quotes = []
    for k, a, b in chunks:
        if k == "Speaker":
            continue
        if k == "LeftSpeaker":
            speaker = max((s for s in speakers if s[1] <= a), default=None)
        elif k == "RightSpeaker":
            speaker = min((s for s in speakers if s[0] >= b), default=None)
        elif k == "Unknown":
            speaker = None
        else:
            raise ValueError("unexpected quote group")
        quotes.append({"content": [a, b], "speaker": list(speaker) if speaker else None, "tag": k})
    return " ".join(words), quotes


def news(path):
    blocks = checked(path, DIRECT).decode().strip().split("\n\n")[:500]
    records, gold = [], {}
    for i, block in enumerate(blocks, 1):
        text, groups = paragraph(block)
        source = f"q{i:03}"
        records.append({"id": source, "origin": "news", "text": text})
        gold[source] = groups
    return records, gold


def reference(records, people, articles, quotes):
    labels = [p for group in people.values() for p in group]
    qs = [q for group in quotes.values() for q in group]
    return {"archive": {"raw": FRUS, "records": checksum(records), "labels": checksum(people),
                        "documents": len(records), "names": len(labels),
                        "linked": sum(bool(p["person"]) for p in labels),
                        "identities": len({p["person"] for p in labels if p["person"]}),
                        "signatures": sum(p["signed"] for p in labels)},
            "news": {"raw": DIRECT, "records": checksum(articles), "labels": checksum(quotes),
                     "paragraphs": len(articles), "tags": dict(Counter(q["tag"] for q in qs)),
                     "linked": sum(bool(q["speaker"]) for q in qs),
                     "empty": sum(not group for group in quotes.values())}}


def inputs(xml, txt):
    return *archive(xml), *news(txt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml", type=Path)
    p.add_argument("txt", type=Path)
    args = p.parse_args()
    print(json.dumps(reference(*inputs(args.xml, args.txt)), indent=2))
