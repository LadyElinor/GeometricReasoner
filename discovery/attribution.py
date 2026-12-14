"""Source-bound hypotheses about people, grammatical roles and reported speech."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from .induce import children, digest, parse_text, span

# English reporting cues, independent of the source domain.
REPORT = frozenset("""
say tell add ask reply answer write state declare announce explain recall insist
warn claim argue note observe report suggest confirm deny acknowledge admit
testify remark comment continue respond tweet post quote conclude
""".split())
QUOTES = re.compile(r'“([^“”]+)”|"([^"]+)"')
PREFIX = {"mr", "mrs", "ms", "miss", "dr", "sir", "prof"}


def personal_name(ent):
    words = [t.text.casefold().strip(".") for t in ent
             if not t.is_punct and t.tag_ != "POS" and not t.is_space]
    while len(words) > 1 and words[0] in PREFIX:
        words.pop(0)
    return tuple(words)


def reference(source, bounds):
    return f"{source}:{bounds[0]}:{bounds[1]}"


def names(docs):
    """A short form requires one distinct full form in the available packet."""
    full = defaultdict(dict)
    people = {}
    for source, doc in docs.items():
        for ent in doc.ents:
            if ent.label_ != "PERSON":
                continue
            words = personal_name(ent)
            if not words or not any(c.isalpha() for c in words[-1]):
                continue
            bounds = [ent.start_char, ent.end_char]
            people[source, ent.root.i] = (words, bounds)
            if len(words) > 1:
                full[words[-1]].setdefault(words, reference(source, bounds))
    return people, full


def participant(source, bounds, kind, person=None, via=None):
    return {"id": reference(source, bounds), "source": source, "span": bounds,
            "kind": kind, "person": person, "via": via}


def resolve_people(source, doc, people, full):
    mentions = {}
    roles = defaultdict(dict)
    previous = []
    previous_end = 0
    for sentence in doc.sents:
        present = []
        # An explicit name, role, or unresolved proper noun competes for reference.
        for t in sentence:
            item = people.get((source, t.i))
            if item:
                words, bounds = item
                if len(words) > 1:
                    m = participant(source, bounds, "name", " ".join(words))
                else:
                    m = surname(source, bounds, words[0], full)
                mentions[t.i] = m
            elif t.pos_ == "PROPN" and t.lower_ in full and t.dep_ != "compound":
                mentions[t.i] = surname(source, span(t), t.lower_, full)

        def explicit_role(person, role):
            # A restrictive apposition or title, locally witnessed in this document.
            if person["person"] and role.pos_ in ("NOUN", "PROPN"):
                if not role.conjuncts and not children(role, "poss", "prep", "relcl"):
                    key = role.lemma_.casefold()
                    roles[key].setdefault(person["person"], (person["id"], span(role)))

        for t in sentence:
            if t.i not in mentions:
                continue
            person = mentions[t.i]
            for app in children(t, "appos"):
                if children(app, "det"):
                    explicit_role(person, app)
            if t.dep_ == "appos" and children(t.head, "det"):
                explicit_role(person, t.head)
            for title in children(t, "compound"):
                if title.idx < person["span"][0] and title.text.istitle():
                    explicit_role(person, title)

        for t in sentence:
            m = mentions.get(t.i)
            if not m and t.pos_ in ("NOUN", "PROPN") and any(
                    d.lower_ == "the" for d in children(t, "det")):
                options = roles.get(t.lemma_.casefold(), {})
                if len(options) == 1 and not children(t, "poss", "prep", "amod", "compound"):
                    name, (via, role_span) = next(iter(options.items()))
                    if role_span[0] <= t.idx:
                        m = participant(source, span(t), "role", name, via)
                        m["role_span"] = role_span
            if not m and t.lower_ in ("he", "she") and t.dep_ in ("nsubj", "nsubjpass"):
                # No gender guessing, pronoun chains, or crossing a paragraph break.
                gap = doc.text[previous_end:sentence.start_char]
                if len(previous) == 1 and previous[0] and "\n" not in gap:
                    prior = previous[0]
                    if prior["person"] and prior["kind"] != "pronoun" and not present:
                        m = participant(source, span(t), "pronoun", prior["person"], prior["id"])
                if not m:
                    m = participant(source, span(t), "unresolved")
            if m:
                mentions[t.i] = m
                present.append(m)
            elif (t.pos_ == "PROPN" and t.dep_ != "compound"
                  or t.pos_ in ("NOUN", "PRON") and t.dep_ in ("nsubj", "dobj", "nsubjpass")):
                present.append(None)
        previous = present
        previous_end = span(next((t for t in reversed(list(sentence)) if not t.is_space),
                                 sentence[-1]))[1]
    return mentions


def surname(source, bounds, word, full):
    choices = full.get(word, {})
    if len(choices) == 1:
        form, via = next(iter(choices.items()))
        return participant(source, bounds, "surname", " ".join(form), via)
    return participant(source, bounds, "ambiguous" if choices else "short")


def subject(v):
    actors = children(v, "nsubj")
    if children(v, "nsubjpass"):
        actors = [x for a in children(v, "agent") for x in children(a, "pobj")]
    return actors[0] if len(actors) == 1 and not actors[0].conjuncts else None


def speech(source, doc, people):
    """Direct and indirect attributions. A speech act cannot prove its content."""
    quotes = [(m.start(), m.end()) for m in QUOTES.finditer(doc.text)]
    clauses = []
    roles = []
    for v in doc:
        if v.pos_ not in ("VERB", "AUX") or v.dep_ in ("aux", "auxpass"):
            continue
        event = f"{source}:{v.idx}"
        actor = subject(v)
        objects = children(v, "nsubjpass", "dobj", "iobj", "dative")
        for role, args in (("actor", [actor] if actor is not None else []), ("object", objects)):
            for t in args:
                if t.i in people:
                    roles.append({"event": event, "verb": span(v), "role": role,
                                  "mention": people[t.i]["id"]})
        if v.lemma_.casefold() not in REPORT or actor is None:
            continue
        person = people.get(actor.i)
        if person is None:
            continue
        scope = [v, *v.ancestors]
        negative = any(children(x, "neg") for x in scope)
        qualified = any(t.tag_ == "MD" for x in scope for t in children(x, "aux"))
        conditional = any(t.lower_ in ("if", "unless", "provided")
                          for x in scope for clause in (x, *children(x, "advcl"))
                          for t in children(clause, "mark"))
        complements = children(v, "ccomp")
        clauses.append((v, complements, {"event": event, "source": source, "cue": span(v),
                        "speaker": person["id"], "negative": negative, "modal": qualified,
                        "conditional": conditional, "embedded": v.dep_ != "ROOT",
                        "parents": [f"{source}:{t.idx}" for t in v.ancestors
                                    if t.lemma_.casefold() in REPORT]}))

    reports = []
    for lo, hi in quotes:
        options = []
        for _, complements, claim in clauses:
            a, b = claim["cue"]
            if any(x <= a < y for x, y in quotes):
                continue
            if any(lo < c.idx < hi for c in complements):
                options.append((0, claim))
            elif b <= lo or hi <= a:
                gap = doc.text[b:lo] if b <= lo else doc.text[hi:a]
                if len(gap) < 75 and not re.search(r'[.!?\n"“”]', gap):
                    options.append((1, claim))
        if options:
            best = min(level for level, _ in options)
            winners = [c for level, c in options if level == best]
            if len(winners) == 1:
                reports.append({**winners[0], "kind": "direct", "content": [lo + 1, hi - 1]})
    for _, complements, claim in clauses:
        for c in complements:
            if not any(lo <= c.idx < hi for lo, hi in quotes):
                reports.append({**claim, "kind": "indirect",
                                "content": [c.left_edge.idx, span(c.right_edge)[1]]})
    return roles, reports


def annotate(records, *, retain=None, withdraw=()):
    """Input is only opaque source ID, origin and plain text. Rebuild each snapshot."""
    if any(set(r) != {"id", "origin", "text"} or any(
            not isinstance(v, str) or not v.strip() for v in r.values()) for r in records):
        raise ValueError("expected id, origin and text only")
    ids = {r["id"] for r in records}
    keep = ids if retain is None else set(retain)
    if len(ids) != len(records) or not (keep | set(withdraw)) <= ids:
        raise ValueError("duplicate or unknown source")
    retained = sorted((r for r in records if r["id"] in keep - set(withdraw)), key=lambda r: r["id"])
    docs = {r["id"]: parse_text(r["text"]) for r in retained}
    people, full = names(docs)
    result = {"review_only": True, "sources": {r["id"]: digest(r["text"]) for r in retained},
              "origins": {r["id"]: r["origin"] for r in retained},
              "mentions": {}, "roles": [], "reports": [], "signatures": []}
    for source, doc in docs.items():
        mentions = resolve_people(source, doc, people, full)
        result["mentions"].update((m["id"], m) for m in mentions.values())
        roles, reports = speech(source, doc, mentions)
        result["roles"].extend(roles)
        result["reports"].extend(reports)
        last = doc.text.rstrip().rsplit("\n", 1)
        if len(last) == 2:
            closing = last[1].strip()
            for m in mentions.values():
                a, b = m["span"]
                if (m["kind"] in {"short", "name", "surname", "ambiguous"}
                        and b == len(doc.text.rstrip()) and doc.text[a:b] == closing):
                    result["signatures"].append({"source": source, "signer": m["id"]})
    return result


def explain(graph, event):
    """Join a ranked event to its participants and enclosing or originating reports."""
    source = event["source"]
    lo, hi = event["verb"]
    roles = [r for r in graph["roles"] if r["event"] == event["id"]]
    reports = [r for r in graph["reports"] if r["source"] == source and (
        r["event"] == event["id"] or r["content"][0] <= lo < hi <= r["content"][1])]
    pending = [r["mention"] for r in roles] + [r["speaker"] for r in reports]
    mentions = {}
    while pending:
        key = pending.pop()
        if key in mentions:
            continue
        m = graph["mentions"][key]
        mentions[key] = m
        if m["via"]:
            pending.append(m["via"])
    return {"roles": roles, "reports": reports, "mentions": mentions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--retain", nargs="+")
    parser.add_argument("--withdraw", nargs="+", default=[])
    args = parser.parse_args()
    print(json.dumps(annotate(json.loads(args.packet.read_text()), retain=args.retain,
                              withdraw=args.withdraw), indent=2))
