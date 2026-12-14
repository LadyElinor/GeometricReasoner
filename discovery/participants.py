"""Separate a possible name expansion from a repeated spelling for human review."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .attribution import annotate, personal_name, reference
from .induce import parse_text


def form(ent):
    words = personal_name(ent)
    if len(words) < 2:
        return words
    # Titles can be misclassified as given names. Ignore non-initial abbreviations,
    # plural common nouns and ordinary nouns preceding a proper name.
    tokens = [t for t in ent if not t.is_punct and t.tag_ != "POS" and not t.is_space]
    tokens = tokens[-len(words):]
    while len(tokens) > 1:
        t = tokens[0]
        if t.pos_ == "NOUN" or (t.text.endswith(".") and len(t.text) > 2):
            tokens.pop(0)
        else:
            break
    return words[-len(tokens):]


def normalize(variants):
    """Only collapse missing middle initials when the observed forms agree."""
    middles = defaultdict(set)
    for words in variants:
        if len(words) >= 3:
            middles[words[0], words[-1]].add(words[1:-1])
    keys = {}
    for words in variants:
        first, last = words[0], words[-1]
        if (len(words) == 3 and len(words[1]) == 1
                and len(middles[first, last]) == 1):
            keys[words] = (first, last)
        else:
            keys[words] = words
    return keys


def enrich(graph, texts):
    """Add a second candidate index without changing any frozen person or event IDs."""
    mentions = graph["mentions"]
    forms = {}
    variants = defaultdict(dict)
    for source in sorted(texts):
        for ent in parse_text(texts[source]).ents:
            key = reference(source, [ent.start_char, ent.end_char])
            if ent.label_ != "PERSON" or key not in mentions:
                continue
            words = form(ent)
            if not words:
                continue
            forms[key] = words
            if len(words) > 1:
                variants[words[-1]].setdefault(words, key)
    expanded = {}
    anchors = defaultdict(dict)
    for last, options in variants.items():
        for words, target in normalize(options).items():
            expanded[words] = target
            anchors[last].setdefault(target, options[words])

    links = {}
    for key, item in mentions.items():
        a, b = item["span"]
        phrase = " ".join(texts[item["source"]][a:b].casefold().split())
        words = forms.get(key, (phrase,))
        name, via = None, None
        if item["kind"] in ("role", "pronoun", "unresolved"):
            # Keep anaphora occurrence-local unless an explicit antecedent resolves.
            continue
        if len(words) > 1:
            name = expanded[words]
        else:
            pool = anchors.get(words[-1], {})
            if len(pool) == 1:
                candidate, evidence = next(iter(pool.items()))
                if len(candidate[0]) > 1:
                    name, via = candidate, evidence
        links[key] = {"key": "name:" + " ".join(name) if name else "spelling:" + phrase,
                      "basis": "expanded" if via else "full" if name else "spelling_only",
                      "via": via}

    for key, item in mentions.items():
        if key in links:
            continue
        via = item["via"]
        if via in links and links[via]["basis"] != "spelling_only":
            links[key] = {"key": links[via]["key"], "basis": item["kind"], "via": via}
        else:
            links[key] = {"key": None, "basis": "unresolved", "via": None}
    return links


def resolve(records, *, retain=None, withdraw=()):
    graph = annotate(records, retain=retain, withdraw=withdraw)
    texts = {r["id"]: r["text"] for r in records if r["id"] in graph["sources"]}
    graph["review_links"] = enrich(graph, texts)
    return graph


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--retain", nargs="+")
    p.add_argument("--withdraw", nargs="+", default=[])
    args = p.parse_args()
    print(json.dumps(resolve(json.loads(args.packet.read_text()), retain=args.retain,
                             withdraw=args.withdraw), indent=2))
