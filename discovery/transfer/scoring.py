"""Score independent reference spans after inference. No reader imports."""

from collections import Counter
from itertools import combinations


def metrics(tp, predicted, gold):
    def ratio(n, d):
        return round(n / d, 6) if d else None

    return {"gold": gold, "predicted": predicted, "correct": tp, "wrong": predicted - tp,
            "missed": gold - tp, "precision": ratio(tp, predicted), "recall": ratio(tp, gold),
            "f1": ratio(2 * tp, predicted + gold)}


def surface(text):
    return " ".join(text.casefold().split())


def aligned(records, people, graph, old):
    """Exact annotated endpoints only. Never supply mention offsets to inference."""
    for doc in records:
        source = doc["id"]
        for p in people[source]:
            if not p["person"]:
                continue
            a, b = p["span"]
            key = f"{source}:{a}:{b}"
            mention = graph["mentions"].get(key)
            name = surface(doc["text"][a:b])
            yield {"id": key, "source": source, "gold": p["person"], "surface": name,
                   "signed": p["signed"] and key in {s["signer"] for s in graph["signatures"]},
                   "exact": name if mention else None,
                   "previous": old.get(name, {}).get("name", name) if mention else None,
                   "resolved": mention["person"] if mention else None}


def archive_scores(records, people, graph, old):
    rows = list(aligned(records, people, graph, old))
    methods = ("exact", "previous", "resolved")
    counts = Counter()
    examples = {}
    signer_links = Counter()
    for x, y in combinations(rows, 2):
        if x["source"] == y["source"]:
            continue
        same = x["gold"] == y["gold"]
        different = x["surface"] != y["surface"]
        categories = ["all"]
        if different:
            categories.append("changed_wording")
        if x["signed"] or y["signed"]:
            categories.append("from_located_signature")
        if same:
            counts.update(categories)
        for method in methods:
            if not x[method] or x[method] != y[method]:
                continue
            for k in categories:
                counts[k, method, same] += 1
            if method == "resolved":
                for item in (x, y):
                    if item["signed"]:
                        signer_links[item["id"], same] += 1
                key = "wrong" if not same else "different_hit" if different else "same_hit"
                examples.setdefault(key, [x["id"], y["id"]])
        if same and (not x["resolved"] or x["resolved"] != y["resolved"]):
            examples.setdefault("missed", [x["id"], y["id"]])
    gold = {f'{d["id"]}:{a}:{b}' for d in records for p in people[d["id"]] if p["signed"]
            for a, b in [p["span"]]}
    predicted = {s["signer"] for s in graph["signatures"]}
    linked = [k for k in gold & predicted if signer_links[k, True] and not signer_links[k, False]]
    return {"documents": len(records), "linked_mentions": len(rows),
            "detected": sum(bool(r["exact"]) for r in rows),
            "resolved": sum(bool(r["resolved"]) for r in rows),
            "signatures": metrics(len(gold & predicted), len(predicted), len(gold)),
            "signers_with_only_correct_cross_document_links": sorted(linked),
            "pairs": {k: {m: metrics(counts[k, m, True],
                                     counts[k, m, True] + counts[k, m, False], counts[k])
                          for m in methods}
                      for k in ("all", "changed_wording", "from_located_signature")},
            "examples": examples}


def trim(text, a, b):
    while a < b and text[a].isspace():
        a += 1
    while a < b and text[b-1].isspace():
        b -= 1
    return a, b


def proximity(source, text, boundaries, people):
    for lo, hi in boundaries:
        choices = [(lo - b if b <= lo else a - hi, a, b)
                   for a, b in people if b <= lo or a >= hi]
        if choices:
            _, a, b = min(choices)
            yield (source, *trim(text, lo+1, hi-1), a, b)


def joint(records, labels, proposed):
    sources = {d["id"] for d in records}
    gold = {(s, *q["content"], *q["speaker"]) for s in sources for q in labels[s] if q["speaker"]}
    unknown = {(s, *q["content"]) for s in sources for q in labels[s] if q["tag"] == "Unknown"}
    exact = gold & proposed
    target = {k[:3] for k in gold}
    spans = {k[:3] for k in proposed}
    wrong = [k for k in proposed - gold if k[:3] in target]
    return {"joint": metrics(len(exact), len(proposed), len(gold)),
            "wrong_speaker_at_exact_quote": len(wrong),
            "unmatched_quote_span": len(target - spans),
            "attributed_despite_unknown": len(spans & unknown),
            "predictions_in_empty_paragraphs": sum(not labels[k[0]] for k in proposed),
            "examples": {k: sorted(v)[:3] for k, v in (
                ("correct", exact), ("wrong_speaker", wrong), ("unrecovered", gold - proposed))}}
