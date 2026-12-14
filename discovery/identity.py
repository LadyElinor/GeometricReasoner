"""Reversible, review-only comparisons of competing personal names."""

import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from .attribution import PREFIX, reference
from .induce import parse_text
from .participants import resolve

SIGNALS = ("time", "position", "participants", "document")
DATE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|[A-Z][a-z]+ \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]+ \d{4})\b")
TITLE = re.compile(r"\b([A-Z][a-z]{2,}\.?)" r"(?: of (?:the )?([A-Z][\w-]*(?: [A-Z][\w-]*){0,2}))?[ \t]+$")
AFTER = re.compile(r"(?:, *|\n)(?:the )?([A-Z][a-z]{2,})"
                   r"(?: of (?:the )?([A-Z][\w-]*(?: [A-Z][\w-]*){0,2}))?(?=,|\n|$)")


def dateline(text):
    """Use only a unique, complete date in a short opening line."""
    start = 0
    for line in text.splitlines(keepends=True)[:2]:
        if len(line) > 110:
            break
        matches = list(DATE.finditer(line))
        if len(matches) > 1:
            return None
        if matches:
            m, = matches
            for fmt in ("%Y-%m-%d", "%B %d %Y", "%d %B %Y"):
                try:
                    day = datetime.strptime(m[0].replace(",", ""), fmt).date()
                except ValueError:
                    continue
                return {"day": day.isoformat(), "span": [start + m.start(), start + m.end()]}
            return None
        start += len(line)
    return None


def position(text, a, b):
    """Adjacent capitalized title or apposition. Never infer an office from a directory."""
    def cue(m, start):
        word = m[1].casefold()
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        return {"word": word, "span": [start + m.start(1), start + m.end(2 if m[2] else 1)],
                "unit": m[2].casefold() if m[2] else None}

    prefix = text[max(0, a - 64):a]
    lead = TITLE.search(prefix)
    if lead:
        token = lead[1].casefold().rstrip(".")
        if token not in PREFIX | {"and", "the", "from", "for", "dear", "when", "that", "with"}:
            return cue(lead, a-len(prefix))
    tail = AFTER.match(text[b:b+64])
    if tail:
        return cue(tail, b)
    return None


def names(graph, texts):
    """Reuse the frozen roster, adding exact repetitions of attested short forms."""
    entries = {}
    seen = defaultdict(list)
    used = defaultdict(set)
    for key, item in graph["mentions"].items():
        if item["kind"] in ("pronoun", "role", "unresolved"):
            continue
        source, (a, b) = item["source"], item["span"]
        old = graph["review_links"][key]
        name = " ".join(texts[source][a:b].casefold().split())
        if not name:
            continue
        entries[key] = {"source": source, "span": [a, b], "surface": name,
                        "prior_via": old["via"], "baseline": old["key"], "full": old["basis"] == "full"}
        used[source].update(range(a, b))
        if name.isalpha() and len(name) >= 3 and not entries[key]["full"]:
            seen[name].append(key)
    for source, text in sorted(texts.items()):
        for t in parse_text(text):
            if (t.lower_ not in seen or not t.text[0].isupper() or t.idx in used[source]
                    or t.is_stop or t.dep_ == "compound" or t.ent_type_ in ("DATE", "TIME")):
                continue
            first = seen[t.lower_][0]
            a, b = t.idx, t.idx + len(t)
            entries[reference(source, [a, b])] = {
                "source": source, "span": [a, b], "surface": t.lower_, "full": False,
                "baseline": entries[first]["baseline"], "repeated_from": first}
    return entries


def prepare(graph, texts):
    """Extract all signals from the currently retained text with witness offsets."""
    entries = names(graph, texts)
    docs = {}
    for source, text in sorted(texts.items()):
        people = [(k, x) for k, x in entries.items() if x["source"] == source]
        terms = [(t.lower_, t.idx, t.idx + len(t)) for t in parse_text(text)
                 if t.is_alpha and len(t) > 3 and not t.is_stop and t.pos_ in ("NOUN", "VERB", "ADJ")]
        docs[source] = dateline(text)
        for _, item in people:
            a, b = item["span"]
            item["position"] = position(text, a, b)
            if item["position"]:
                u = item["position"]["span"][0]
                if any(x["span"][0] <= u < x["span"][1] for _, x in people):
                    item["position"] = None
            first = re.search(r"\b([A-Z][a-z]+) +\($", text[max(0, a-40):a])
            if first and text[b:b+1] == ")":
                item["given"] = [a-len(first[0]), a-len(first[0])+len(first[1])]
                item["given_word"] = first[1].casefold()
            item["neighbors"] = {}
            for other, x in people:
                if (len(x["surface"]) > 1 and abs(x["span"][0]-a) <= 500 and x["surface"].split()[-1] != item["surface"].split()[-1]
                        and "repeated_from" not in x):
                    item["neighbors"].setdefault(x["surface"].split()[-1], other)
            item["terms"] = {}
            for word, lo, hi in terms:
                if abs(lo-a) <= 240 and (hi <= a or lo >= b):
                    item["terms"].setdefault(word, [lo, hi])
    return entries, docs


def compare(item, other, dates, enabled):
    """Compare a short form to one occurrence, retaining the actual evidence."""
    cues = {}
    score = 0
    left, right = item["source"], other["source"]
    if "document" in enabled:
        if item.get("given") and item["given_word"] == other["surface"].split()[0]:
            cues["parenthetical"] = True
            score += 20
        if left == right:
            cues["same_document"] = True
            score += 4
        shared = sorted(item["terms"].keys() & other["terms"].keys())[:3]
        if shared:
            cues["terms"] = [[item["terms"][k], other["terms"][k]] for k in shared]
            score += len(shared)
    if "time" in enabled and dates[left] and dates[right] and left != right:
        days = abs((date.fromisoformat(dates[left]["day"]) - date.fromisoformat(dates[right]["day"])).days)
        cues["days"] = days
        score += 2 if days <= 30 else 1 if days <= 180 else -2 if days > 730 else 0
    if "position" in enabled and item["position"] and other["position"]:
        a, b = (x["position"]["word"] for x in (item, other))
        match = (a == b or (a.endswith(".") and b.startswith(a[:-1]))
                 or (b.endswith(".") and a.startswith(b[:-1])))
        unit, other_unit = item["position"]["unit"], other["position"]["unit"]
        if unit and other_unit:
            cues["same_unit"] = unit == other_unit
            match = match and unit == other_unit
        cues["position_match"] = match
        score += 16 if match else -7
    if "participants" in enabled:
        common = sorted(item["neighbors"].keys() & other["neighbors"].keys())[:2]
        if common:
            cues["neighbors"] = [[item["neighbors"][k], other["neighbors"][k]] for k in common]
            score += 3 * len(common)
    return score, cues


def decide(entries, dates, enabled=SIGNALS):
    """One best witness per distinct full name. Never count repeated mentions as votes."""
    roster = defaultdict(lambda: defaultdict(list))
    for key, entry in entries.items():
        if entry["full"]:
            name = entry["baseline"]
            if len(name.removeprefix("name:").split()[0]) > 1 and len(name.split()[-1]) > 1:
                roster[name.split()[-1]][name].append(key)
    result = {}
    for key, item in entries.items():
        base = item["baseline"]
        choices = roster.get(item["surface"], {})
        result[key] = {"key": base, "basis": "unchanged"}
        if item["full"] or not choices:
            continue
        options = []
        for name, anchors in choices.items():
            best = []
            for anchor in anchors:
                score, cues = compare(item, entries[anchor], dates, enabled)
                best.append({"name": name, "via": anchor, "score": score, "cues": cues})
            options.append(min(best, key=lambda x: (-x["score"], x["via"])))
        options.sort(key=lambda x: (-x["score"], x["name"]))
        first = options[0]
        cues = first["cues"]
        clear = len(options) == 1 or first["score"] >= options[1]["score"] + 3
        # Dates alone cannot resolve a name. A conflicting title withholds expansion.
        support = (cues.get("position_match") or cues.get("parenthetical")
                   or (cues.get("same_document") and (cues.get("neighbors") or cues.get("terms")))
                   or len(cues.get("neighbors", [])) >= 2 and cues.get("terms"))
        if clear and first["score"] >= 6 and support and cues.get("position_match") is not False:
            result[key] = {"key": first["name"], "basis": "context", "options": options}
        elif len(options) == 1 and cues.get("position_match") is False:
            result[key] = {"key": "spelling:" + item["surface"], "basis": "conflict", "options": options}
        elif len(options) > 1:
            result[key] = {"key": "spelling:" + item["surface"], "basis": "unresolved",
                           "options": options}
        else:
            result[key]["options"] = options
    return result


def comparison(entries, links, a, b):
    """Two review lanes. A spelling fallback can never bridge different winners."""
    x, y = links[a], links[b]
    if entries[a]["source"] == entries[b]["source"]:
        return None
    if x["key"] and x["key"] == y["key"]:
        return "spelling_only" if x["key"].startswith("spelling:") else "name_candidate"
    if ("unresolved" in (x["basis"], y["basis"]) and
            entries[a]["surface"] == entries[b]["surface"]):
        return "spelling_only"
    return None


def analyze(records, *, retain=None, withdraw=(), through=None):
    """Apply a dateline cutoff before parsing. Undated records then remain unavailable."""
    omitted = set(withdraw)
    if through is not None:
        for r in records:
            stamp = dateline(r["text"])
            if stamp is None or date.fromisoformat(stamp["day"]) > through:
                omitted.add(r["id"])
    graph = resolve(records, retain=retain, withdraw=omitted)
    texts = {r["id"]: r["text"] for r in records if r["id"] in graph["sources"]}
    entries, dates = prepare(graph, texts)
    return {"review_only": True, "sources": graph["sources"], "origins": graph["origins"],
            "dates": dates, "mentions": entries, "decisions": decide(entries, dates)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("--retain", nargs="+")
    p.add_argument("--withdraw", nargs="+", default=[])
    p.add_argument("--through", type=date.fromisoformat, help="inclusive ISO dateline cutoff")
    args = p.parse_args()
    print(json.dumps(analyze(json.loads(Path(args.packet).read_text()), retain=args.retain,
                             withdraw=args.withdraw, through=args.through), indent=2))
