"""English mention candidates and a separate, stricter signed proposition graph."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from geometric_reasoner.conditions import applicability

from .conditional import construct as conditional
from .conditional import opportunity, repair, resolve
from .induce import children, digest, infer, key, parse_text, phrase, span

NOMINAL = {"NOUN", "PROPN"}
OBJECT = ("dobj", "attr", "acomp", "oprd")


def bindings(docs):
    """Require a contiguous, explicit naming construction. Retain competing names."""
    options = defaultdict(lambda: defaultdict(list))
    for source, doc in docs.items():
        for t in doc:
            if t.pos_ != "PROPN":
                continue
            full = phrase(t)
            if " " not in full["name"] or t.ent_type_ != "PERSON":
                continue
            tokens = doc.char_span(*full["span"])
            if (tokens[0].ent_iob_ != "B" or t.ent_iob_ != "I"
                    or not all(x.pos_ == "PROPN" and x.ent_type_ == "PERSON"
                               and x.text.istitle() and x.text[0].isalpha() for x in tokens)):
                continue
            options[t.lemma_.lower()][full["name"]].append([source, *full["span"]])
            for a in children(t, "appos"):
                # NAME, the ROLE, ... with no intervening clause or PP.
                chunk = doc[t.i + 1:a.i]
                if (a.pos_ == "NOUN" and len(chunk) >= 2 and chunk[0].text == ","
                        and chunk[1].lower_ == "the" and a.i + 1 < len(doc)
                        and doc[a.i + 1].text == "," and all(
                            x.dep_ in ("compound", "amod") for x in chunk[2:])):
                    options[phrase(a)["name"]][full["name"]].append(
                        [source, full["span"][0], span(a)[1]])
    return {k: {"name": next(iter(v)), "spans": next(iter(v.values()))}
            for k, v in options.items() if len(v) == 1 and k not in v}


def fragment(t):
    """Keep the exact tokens in the subtree, including inner negation and modality."""
    tokens = list(t.subtree)
    return {"role": t.dep_, "root": span(t),
            "span": [tokens[0].idx, span(tokens[-1])[1]],
            "digest": digest(json.dumps([x.lower_ for x in tokens if not x.is_punct]))}


def roots(v, passive):
    subjects = children(v, "nsubj", "nsubjpass")
    if not subjects and v.dep_ == "conj":
        subjects = children(v.head, "nsubj", "nsubjpass")
    if passive:
        agents = [x for c in children(v, "agent") for x in children(c, "pobj")]
        return agents, subjects
    return subjects, children(v, *OBJECT)


def mentions(root):
    yield root, "direct"
    for c in root.conjuncts:
        if c.pos_ in NOMINAL:
            yield c, "coordinate"
    # A repeated head with parallel infinitives can attach to the inner
    # object instead of its outer coordinate. Preserve it as an alternative.
    for action in children(root, "acl"):
        for obj in children(action, "dobj"):
            for c in obj.conjuncts:
                if c.lemma_ == root.lemma_ and children(c, "acl"):
                    yield c, "parallel"
    # A partitive licenses a mention of the collection, never a claim about all of it.
    if root.pos_ in ("PRON", "DET", "NUM"):
        for quantifier in (root, *root.conjuncts):
            for p in children(quantifier, "prep"):
                if p.lower_ == "of":
                    for x in children(p, "pobj"):
                        yield x, "partitive"


def candidates(e, v, names, recent):
    actors, objects = roots(v, e["passive"])
    seen = set()
    for role, roots_ in (("actor", actors), ("object", objects)):
        items = [(t, kind) for root in roots_ for t, kind in mentions(root)]
        if role == "object" and not objects and not e["passive"]:
            # Ambiguous participle between a finite verb and a noun. Mention only.
            for part in children(v, "xcomp"):
                if part.i == v.i + 1 and part.tag_ == "VBN":
                    items.extend((o, "participle") for o in children(part, "dobj")
                                 if o.i == part.i + 1)
        for t, kind in items:
            arg = phrase(t)
            if t.pos_ not in NOMINAL:
                continue
            purposes = [c for c in children(t, "acl", "relcl")
                        if any(x.tag_ == "TO" for x in children(c, "aux"))]
            context = [x.lemma_.lower() for x in purposes]
            number = t.morph.get("Number")
            name = names.get(arg["name"], {}).get("name", arg["name"])
            targets = [phrase(obj)["name"] for purpose in purposes
                       for obj in children(purpose, "dobj", "attr")]
            group = [name, number, context, targets]
            ref = None
            if any(x.lower_ in ("this", "these") for x in children(t, "det")) and not context:
                possible = [m for m in recent[t.lower_] if m["sentence"][1] < t.idx
                            and 0 <= v.sent.start_char - m["sentence"][1] <= 2]
                possible = [m for m in possible if m["group"][:2] == group[:2]]
                if len(possible) == 1:
                    ref = possible[0]["id"]
                    group = possible[0]["group"]
                else:
                    group = [*group, e["id"], t.idx]
            if context and not targets and any(x.lower_ == "the" for x in children(t, "det")):
                # Ellipsis can inherit a unique local purpose object. Do not
                # equate two requests to perform the same verb on different things.
                options = [m for m in recent[t.lower_] if m["group"][:3] == group[:3]
                           and m["group"][3] and 0 < t.idx - m["span"][1] <= 512]
                if options and len({tuple(m["group"][3]) for m in options}) == 1:
                    ref, group = options[-1]["id"], options[-1]["group"]
                elif options:
                    group = [*group, e["id"], t.idx]
            item = {"id": f'{e["id"]}/{role}/{t.idx}', "event": e["id"],
                    "source": e["source"], "sentence": e["span"], "role": role, "kind": kind,
                    "span": arg["span"], "name": arg["name"], "head": arg["head"],
                    "group": group, "antecedent": ref, "purpose": [span(x) for x in purposes]}
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            recent[t.lower_].append(item)
            yield item


def argument(t, names):
    arg = phrase(t)
    term = names.get(arg["name"], {}).get("name", arg["name"])
    extra = []
    for c in t.children:
        if c.dep_ == "punct" or (c.dep_ == "det" and c.lower_ == "the"):
            continue
        if c.dep_ == "appos" and names.get(phrase(c)["name"], {}).get("name") == term:
            continue
        if c.dep_ in ("compound", "amod", "poss", "flat", "nummod") and all(
                x.dep_ in ("compound", "amod", "poss", "flat", "nummod", "case") for x in c.subtree):
            continue
        extra.append(fragment(c))
    return {"name": term, "span": arg["span"], "number": t.morph.get("Number"),
            "binding": arg["name"] if term != arg["name"] else None, "extra": extra}


def proposition(e, v, names):
    actors, objects = roots(v, e["passive"])
    args = {k: [argument(t, names) for t in ts]
            for k, ts in (("actor", actors), ("object", objects))}
    parts = []
    if v.dep_ == "conj" and not children(v, "nsubj", "nsubjpass"):
        # The second verb may inherit a modal, a denial or a conditional.
        # Keep the entire clause and withhold it as a standalone assertion.
        e["embedded"] = True
        parts.append({**fragment(v.head), "role": "shared_clause"})
    for t in v.children:
        if t in actors or t in objects or t.dep_ in ("punct", "auxpass", "prt"):
            continue
        if t.dep_ == "neg" and t.lower_ in ("not", "n't", "n’t"):
            continue
        if t.dep_ == "agent" and e["passive"] and actors:
            continue
        if t.dep_ == "aux" and t.lemma_ == "do":
            continue
        if t.dep_ == "mark" and e["condition"] == t.lower_:
            continue
        if t.dep_ == "advcl" and any(m.lower_ == "if" for m in children(t, "mark")) and e["requires"]:
            continue
        parts.append(fragment(t))
    finite = next((x for x in children(v, "aux", "auxpass") if x.tag_ in ("VBD", "VBP", "VBZ")), v)
    tense = finite.morph.get("Tense")
    # Unbound actors, deictic participants and opaque voices stay occurrence-local.
    opaque = (not actors or any(x.pos_ == "PRON" for x in (*actors, *objects))
              or any(x.pos_ == "PRON" for t in (*actors, *objects) for x in t.subtree)
              or any(x.pos_ == "PRON" for c in children(v, "ccomp", "xcomp") for x in c.subtree))

    def signature(pieces):
        return [[x["role"], x["digest"]] for x in pieces]

    identity = [e["predicate"], tense, e["modals"],
                {k: [[a["name"], a["number"], signature(a["extra"])] for a in vals]
                 for k, vals in args.items()}, signature(parts), e["id"] if opaque else None]
    dependencies = sorted({a["binding"] for role in args.values() for a in role if a["binding"]})
    return {"id": digest(json.dumps(identity, sort_keys=True)), "arguments": args,
            "bindings": dependencies,
            "parts": parts, "tense": tense, "opaque": opaque}


def independent(left, right, by_id, origins, names):
    """Conservatively count the sources used to resolve names on each path."""
    def support(ids):
        sources = {by_id[i]["source"] for i in ids}
        for i in ids:
            for alias in by_id[i]["proposition"]["bindings"]:
                sources.update(s for s, _, _ in names[alias]["spans"])
        return {origins[s] for s in sources}

    return support(left).isdisjoint(support(right))


def signed(rows, origins, names):
    """Use the original checked closure with a richer atom, without leaking legacy keys."""
    projected = []
    for e in rows:
        # Identity already encodes roles, times and complement scope.
        projected.append({**e, "predicate": e["proposition"]["id"],
                          "actor": {"shape": "ATOM", "canonical": "proposition"},
                          "object": None, "adjuncts": [], "times": []})
    result = infer(projected, origins)
    findings = {p["predicate"]: result[key(p)] for p in projected}
    by_id = {e["id"]: e for e in rows}
    for finding in findings.values():
        if finding["disjoint_conflict"]:
            proof = finding["paths"]
            finding["disjoint_conflict"] = independent(proof["+"], proof["-"], by_id, origins, names)
    return findings


def modal_paths(rows, origins, paths, names):
    by_id = {e["id"]: e for e in rows}
    direct = defaultdict(list)
    for e in rows:
        if not any(e[k] for k in ("embedded", "modals", "condition", "requires")):
            direct[e["proposition"]["id"]].append(e)
    for effect, path in paths.items():
        e = by_id[effect]
        for g in e["guards"]:
            p = by_id.get(g["premise"])
            if not p:
                continue
            if p["modals"] or p["requires"] or p["times"]:
                # Recheck the existing temporal matches after excluding shared clauses.
                witnesses = [by_id[i] for i in g["for"] + g["against"] if not by_id[i]["embedded"]]
            else:
                witnesses = direct[p["proposition"]["id"]]
            g.update(resolve(p, witnesses, p["cutoffs"], origins))
            if g["separate_origins"]:
                g["separate_origins"] = independent(g["for"], g["against"], by_id, origins, names)
        path["scoped"] = path["scoped"] and not e["embedded"]
        interval = opportunity(e, by_id) if path["scoped"] else None
        path.update(interval=interval, **applicability(
            e["guards"], interval and interval["fits"], scoped=path["scoped"], positive=e["positive"]))


def construct(records):
    graph = conditional(records)
    docs = {r["id"]: repair(parse_text(r["text"]), r["id"])[0] for r in records}
    names = bindings(docs)
    recent = defaultdict(lambda: defaultdict(list))
    groups = defaultdict(list)
    for e in graph["events"]:
        v = docs[e["source"]].char_span(*e["verb"])[0]
        for arg in (e["actor"], e["object"], *[a["target"] for a in e["adjuncts"]]):
            if arg:
                arg["canonical"] = names.get(arg["name"], {}).get("name", arg["name"])
        e["mentions"] = list(candidates(e, v, names, recent[e["source"]]))
        for m in e["mentions"]:
            groups[json.dumps(m["group"])].append(m["id"])
        e["proposition"] = proposition(e, v, names)
    graph["aliases"] = names
    graph["participants"] = {k: ids for k, ids in groups.items() if len(ids) > 1}
    graph["findings"] = signed(graph["events"], graph["origins"], names)
    modal_paths(graph["events"], graph["origins"], graph["paths"], names)
    validate_context(graph, records)
    return graph


def validate_context(graph, records):
    """Check offsets, local links and references. Replay verifies semantic content."""
    texts = {r["id"]: r["text"] for r in records}
    if (graph["sources"] != {k: digest(t) for k, t in texts.items()}
            or graph["origins"] != {r["id"]: r["origin"] for r in records}):
        raise ValueError("source mismatch")
    for binding in graph["aliases"].values():
        if not binding["spans"] or any(src not in texts or not 0 <= a < b <= len(texts[src])
                                       for src, a, b in binding["spans"]):
            raise ValueError("unanchored role")
    mentions_by_id, groups = {}, defaultdict(list)
    for e in graph["events"]:
        a, b = e["span"]
        if digest(texts[e["source"]][a:b].casefold()) != e["passage"]:
            raise ValueError("event span changed")
        prop = e["proposition"]
        if not set(prop["bindings"]) <= graph["aliases"].keys():
            raise ValueError("missing binding")
        parts = list(prop["parts"])
        for role in prop["arguments"].values():
            for arg in role:
                parts.extend(arg["extra"])
                if not a <= arg["span"][0] < arg["span"][1] <= b:
                    raise ValueError("unanchored participant")
        for piece in parts:
            lo, hi = piece["span"]
            if not a <= lo <= piece["root"][0] < piece["root"][1] <= hi <= b:
                raise ValueError("unanchored clause")
        for m in e["mentions"]:
            lo, hi = m["span"]
            if (m["source"] != e["source"] or m["event"] != e["id"] or m["sentence"] != e["span"]
                    or not a <= lo < hi <= b or m["id"] in mentions_by_id
                    or any(not a <= x < y <= b for x, y in m["purpose"])):
                raise ValueError("unanchored mention")
            if m["antecedent"]:
                old = mentions_by_id.get(m["antecedent"])
                if (not old or old["source"] != e["source"] or old["span"][1] >= lo
                        or old["group"] != m["group"]):
                    raise ValueError("unanchored antecedent")
            mentions_by_id[m["id"]] = m
            groups[json.dumps(m["group"])].append(m["id"])
    if graph["participants"] != {k: v for k, v in groups.items() if len(v) > 1}:
        raise ValueError("unsupported group")


def replay(graph, records):
    validate_context(graph, records)
    if graph != construct(records):
        raise ValueError("context graph differs from source replay")


if __name__ == "__main__":
    print(json.dumps(construct(json.loads(Path(sys.argv[1]).read_text()))))
