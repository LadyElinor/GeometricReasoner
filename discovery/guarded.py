"""Review proposed identities with separate evidence for each surname expansion."""

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from .attribution import reference
from .displays import field_index, headers, near_spellings
from .identity import dateline, decide, prepare
from .participants import resolve


def trim_possessives(graph, texts):
    """Keep name offsets distinct from a trailing possessive suffix."""
    moved = {}
    for k, item in graph["mentions"].items():
        doc, (a, b) = item["source"], item["span"]
        if b - a > 2 and texts[doc][b - 2 : b] in ("’s", "'s"):
            dest = reference(doc, [a, b - 2])
            if dest not in graph["mentions"]:
                moved[k] = dest
    if not moved:
        return graph
    result = {**graph, "mentions": {}, "review_links": {}}
    for k, item in graph["mentions"].items():
        new = moved.get(k, k)
        if new != k:
            a, b = item["span"]
            item = {**item, "id": new, "span": [a, b - 2]}
        via = item["via"]
        result["mentions"][new] = {**item, "via": moved.get(via, via)}
        link = graph["review_links"][k]
        result["review_links"][new] = {
            **link,
            "via": moved.get(link["via"], link["via"]),
        }
    for group, field in [
        ("roles", "mention"),
        ("reports", "speaker"),
        ("signatures", "signer"),
    ]:
        result[group] = [
            {**x, field: moved.get(x[field], x[field])} for x in graph[group]
        ]
    return result


def guard(entries, dates):
    """Keep the frozen ranking, but veto unsupported winners including inherited names."""
    links = decide(entries, dates)
    local = defaultdict(set)
    for entry in entries.values():
        if entry["full"]:
            name = entry["baseline"]
            local[entry["source"], name.split()[-1]].add(name)
    for key, item in entries.items():
        link = links[key]
        if item["full"]:
            continue
        options = link.get("options", [])
        if link["basis"] == "context":
            cues = options[0]["cues"]
            # Overlapping windows can present the same token as two witnesses.
            # A title or explicit given name can support a local expansion.
            same = cues.get("same_document", False)
            peers = [(a, b) for a, b in cues.get("neighbors", []) if a != b]
            words = [(a, b) for a, b in cues.get("terms", []) if not same or a != b]
            anchor = entries[options[0]["via"]]
            if cues.get("position_match") or cues.get("parenthetical"):
                link["support"] = (
                    "position" if cues.get("position_match") else "given_name"
                )
                continue
            if len(peers) >= 2 and words:
                link["support"] = "distinct_participants_and_terms"
                continue
            if same and len(local[item["source"], item["surface"]]) == 1:
                if item.get("title") and item["title"]["word"] == anchor.get(
                    "title", {}
                ).get("word"):
                    link["support"] = "local_title"
                    continue
                if (
                    anchor.get("heading")
                    and anchor["heading"][1] <= item["span"][0] <= 500
                ):
                    link["support"] = "opening_name"
                    continue
        if link["basis"] == "conflict":
            continue
        reason = "no_anchor" if not options else "insufficient_evidence"
        if len(options) > 1 and options[0]["score"] - options[1]["score"] < 3:
            reason = "competing_names"
        links[key] = {
            "basis": "unresolved",
            "key": "spelling:" + item["surface"],
            "reason": reason,
            "options": options,
        }
    return links


def review_graph(graph, texts):
    fields, ranges = headers(texts)
    entries, dates = prepare(graph, texts)
    for entry in entries.values():
        a, b = entry["span"]
        text = texts[entry["source"]]
        title = re.search(r"\b(Dr|Prof)\.[ \t]+$", text[max(0, a - 16) : a])
        if title:
            entry["title"] = {
                "word": title[1].casefold(),
                "span": [a - len(title[0]), a - len(title[0]) + len(title[1]) + 1],
            }
        if a == 0 and entry["full"]:
            end = text.find("\n")
            if b <= end <= 100 and not text[:end].rstrip().endswith((".", "?", "!")):
                entry["heading"] = [0, end]

    # Display names can be forwarded or quoted. Keep them out of the body roster.
    def in_header(source, span):
        a, b = span
        return any(a < end and b > start for start, end in ranges.get(source, ()))

    entries = {
        k: v for k, v in entries.items() if not in_header(v["source"], v["span"])
    }
    for key in list(entries):
        first = entries[key].get("repeated_from")
        if first and first not in entries:
            del entries[key]
    for item in entries.values():
        item["neighbors"] = {w: k for w, k in item["neighbors"].items() if k in entries}
        item["terms"] = {
            w: s for w, s in item["terms"].items() if not in_header(item["source"], s)
        }
        if item["position"] and in_header(item["source"], item["position"]["span"]):
            item["position"] = None
        if not item["full"]:
            item["baseline"] = "spelling:" + item["surface"]
            item["prior_via"] = None
    decisions = guard(entries, dates)
    variants = near_spellings(fields)
    for key, row in fields.items():
        spelling = row["spelling"]
        entries[key] = {
            **row,
            "position": None,
            "full": False,
            "baseline": "spelling:" + spelling,
        }
        decisions[key] = {
            "key": "spelling:" + spelling,
            "basis": "display",
            "possible_variants": variants.get(spelling, []),
        }
    return {
        "review_only": True,
        "sources": graph["sources"],
        "origins": graph["origins"],
        "mentions": entries,
        "dates": dates,
        "decisions": decisions,
    }


def analyze(records, *, retain=None, withdraw=(), through=None):
    omitted = set(withdraw)
    if through is not None:
        for r in records:
            stamp = dateline(r["text"])
            if not stamp or date.fromisoformat(stamp["day"]) > through:
                omitted.add(r["id"])
    graph = resolve(records, retain=retain, withdraw=omitted)
    texts = {r["id"]: r["text"] for r in records if r["id"] in graph["sources"]}
    return review_graph(trim_possessives(graph, texts), texts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--through", type=date.fromisoformat)
    p.add_argument("--withdraw", nargs="+", default=[])
    p.add_argument("--retain", nargs="+")
    p.add_argument(
        "--column", help="CSV display-name column, spelling comparisons only"
    )
    p.add_argument("--source-column", help="CSV document identifier")
    args = p.parse_args()
    if bool(args.column) != bool(args.source_column):
        p.error("supply both CSV columns together")
    if args.column:
        if args.column == args.source_column:
            p.error("choose distinct name and document columns")
        if args.through or args.withdraw or args.retain:
            p.error("filter CSV rows before indexing")
        with args.packet.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if any(
                (reader.fieldnames or []).count(k) != 1
                for k in (args.column, args.source_column)
            ):
                p.error("missing or duplicate column")
            output = field_index(
                (row[args.source_column], row[args.column]) for row in reader
            )
    else:
        output = analyze(
            json.loads(args.packet.read_text()),
            retain=args.retain,
            withdraw=args.withdraw,
            through=args.through,
        )
    print(json.dumps(output, indent=2))
