"""English event candidates. No case imports, domain labels or gold vocabulary."""
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from functools import cache
from pathlib import Path

from geometric_reasoner.graph import Rule, evidence, propagate, verify_closure
from geometric_reasoner.model import default_model


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


@cache
def parser():
    import spacy
    return spacy.load("en_core_web_sm")


def children(token, *deps):
    return [c for c in token.children if c.dep_ in deps]


def span(token):
    return [token.idx, token.idx + len(token)]


def phrase(t):
    parts = sorted([t, *range_modifiers(t)], key=lambda x: x.i)
    name = " ".join(x.lemma_.lower() for x in parts)
    return {"name": name, "head": t.lemma_.lower(), "span": [parts[0].idx, span(parts[-1])[1]],
            "shape": t.ent_type_ or t.pos_}


def range_modifiers(t):
    for child in children(t, "compound", "amod", "nummod", "poss", "flat"):
        yield from range_modifiers(child)
        yield child


def calendar(text):
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip().replace(".", ""), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def temporal(sent):
    dates = defaultdict(list)
    for ent in sent.ents:
        if ent.label_ not in {"DATE", "TIME"}:
            continue
        root = ent.root
        path = [root, *root.ancestors]
        verb = next((x for x in path if x.pos_ in ("VERB", "AUX")), None)
        if verb is None:
            continue
        prep = next((x for x in path[:path.index(verb)] if x.pos_ == "ADP"), None)
        cue = prep.lower_ if prep else ""
        kind = ("deadline" if cue in {"by", "until", "before", "within"} else
                "start" if cue in {"from", "since", "after"} else
                "duration" if cue == "for" else "time")
        dates[verb.i].append({"kind": kind, "cue": cue, "raw": ent.text,
                              "date": calendar(ent.text), "span": [ent.start_char, ent.end_char]})
    return dates


def arguments(v):
    subjects = children(v, "nsubj", "nsubjpass")
    if not subjects and v.dep_ == "conj":
        subjects = children(v.head, "nsubj", "nsubjpass")
    if not subjects:
        return None
    sub = subjects[0]
    objects = children(v, "dobj", "attr", "acomp", "oprd")
    passive = sub.dep_ == "nsubjpass"
    if passive:
        agents = [p for c in children(v, "agent") for p in children(c, "pobj")]
        return (phrase(agents[0]) if agents else None), phrase(sub), True
    return phrase(sub), (phrase(objects[0]) if objects else None), False


def window(times):
    """A duration fitting an interval does not confer authority or prove execution."""
    starts = [d for d in times if d["kind"] == "start"]
    ends = [d for d in times if d["kind"] == "deadline"]
    costs = [d for d in times if d["kind"] == "duration"]
    result = {"days": None, "fits": None}
    if len(starts) == len(ends) == 1 and starts[0]["date"] and ends[0]["date"]:
        days = (datetime.fromisoformat(ends[0]["date"]) - datetime.fromisoformat(starts[0]["date"])).days
        result["days"] = days
        if len(costs) == 1 and starts[0]["cue"] == "from" and ends[0]["cue"] in {"by", "until"}:
            m = re.fullmatch(r"(\d+) days?", costs[0]["raw"], re.I)
            if m:
                result["fits"] = 0 <= int(m[1]) <= days
    return result


def events(doc, source):
    for sent in doc.sents:
        dates = temporal(sent)
        rows = {}
        for v in sent:
            if v.pos_ not in {"VERB", "AUX"} or v.dep_ in {"aux", "auxpass"}:
                continue
            args = arguments(v)
            if not args:
                continue
            actor, obj, passive = args
            aux = children(v, "aux")
            modals = [t.lower_ for t in aux if t.tag_ == "MD"]
            links = [{"via": p.lower_, "target": phrase(o)}
                     for p in children(v, "prep") for o in children(p, "pobj")
                     if o.ent_type_ not in {"DATE", "TIME"}]
            mark = next((c.lower_ for c in children(v, "mark")
                         if c.lower_ in {"if", "unless", "provided", "when"}), None)
            nested = v.dep_ not in {"ROOT", "conj"} or (v.dep_ == "conj" and v.head.dep_ != "ROOT")
            if "?" in sent.text or '"' in sent.text or "“" in sent.text:
                nested = True
            rows[v.i] = {
                "id": f"{source}:{v.idx}", "source": source,
                "span": [sent.start_char, sent.end_char], "passage": digest(sent.text.casefold()),
                "predicate": " ".join([v.lemma_.lower(), *[t.lower_ for t in children(v, "prt")]]),
                "verb": span(v), "actor": actor, "object": obj, "adjuncts": links,
                "passive": passive, "positive": not (children(v, "neg") or
                    any(x.lower_ == "no" for arg in children(v, "dobj", "nsubj", "nsubjpass")
                        for x in children(arg, "det"))),
                "modals": modals, "times": dates[v.i], "window": window(dates[v.i]), "condition": mark, "requires": [],
                "embedded": nested,
            }
        for i, row in rows.items():
            for c in children(doc[i], "advcl"):
                if any(t.lower_ in {"if", "unless", "provided", "when"} for t in children(c, "mark")):
                    row["requires"].append(rows[c.i]["id"] if c.i in rows else None)
            yield row


def aliases(docs):
    # A linker is a hypothesis. Require one full form, retain its licensing span.
    options = defaultdict(lambda: defaultdict(list))
    for source, doc in docs:
        for ent in doc.ents:
            if ent.label_ == "PERSON" and 1 < len(ent) <= 4:
                full = phrase(ent.root)["name"]
                if " " in full and full.endswith(" " + ent.root.lower_):
                    options[ent.root.lower_][full].append([source, ent.start_char, ent.end_char])
        for t in doc:
            if t.dep_ == "appos" and t.head.pos_ == "PROPN" and t.pos_ == "NOUN":
                options[phrase(t)["name"]][phrase(t.head)["name"]].append(
                    [source, t.sent.start_char, t.sent.end_char])
    return {k: {"name": next(iter(v)), "spans": next(iter(v.values()))}
            for k, v in options.items() if len(v) == 1 and k not in v}


def key(e):
    def identity(x):
        if x is None or x["shape"] == "PRON":
            return "?" + e["id"]
        return x["canonical"]
    dates = sorted(t["date"] or t["raw"] for t in e["times"])
    return json.dumps([identity(e["actor"]), e["predicate"],
                       identity(e["object"]) if e["object"] else "",
                       [(p["via"], identity(p["target"])) for p in e["adjuncts"]],
                       dates], ensure_ascii=False)


def infer(rows, origins):
    rules, witnesses, by_id = [], [], {r["id"]: r for r in rows}
    for e in rows:
        if e["embedded"] or e["condition"] or e["modals"]:
            continue
        body = []
        for rid in e["requires"]:
            condition = by_id.get(rid)
            if not condition or condition["condition"] != "if" or condition["modals"] or condition["requires"]:
                break
            body.append(("+" if condition["positive"] else "-") + key(condition))
        else:
            if len(body) > 2:
                continue
            witnesses.append([e["id"], *e["requires"]])
            rules.append(Rule(("+" if e["positive"] else "-") + key(e), tuple(body), len(witnesses)))
    model = default_model()

    def close(active):
        trace = propagate(active, model)
        verify_closure(active, trace)
        return trace

    full = close(rules)
    disputed = {s[1:] for s in full if "+" + s[1:] in full and "-" + s[1:] in full}
    clean = close([r for r in rules if r.head[1:] not in disputed])

    def proof(trace, literal):
        return [i for step in evidence(trace, [literal]) for i in witnesses[step["premise"] - 1]]

    results = {}
    for k in sorted({key(e) for e in rows}):
        signs = [s for s in ("+" + k, "-" + k) if s in full]
        status = ("Conflict" if k in disputed else "Unknown" if not signs else
                  "Supported" if signs[0] in clean else "Conditional")
        paths = {s[0]: proof(clean if s in clean else full, s) for s in signs}
        # Different origin labels and different text are necessary, never sufficient,
        # for independent corroboration. Do not count duplicate assertions as votes.
        separate = False
        if status == "Conflict":
            left, right = ([by_id[i] for i in paths[s]] for s in ("+", "-"))
            separate = ({origins[e["source"]] for e in left}.isdisjoint(origins[e["source"]] for e in right)
                        and {e["passage"] for e in left}.isdisjoint(e["passage"] for e in right))
        results[k] = {"status": status, "paths": paths, "disjoint_conflict": separate}
    return results


@cache
def parse_text(text):
    return parser()(text)


def induce(records):
    """Accept only document identity, origin group and normalized raw text."""
    if any(set(r) != {"id", "origin", "text"} or not all(
            isinstance(x, str) and x.strip() for x in r.values()) for r in records):
        raise ValueError("expected id, origin and text")
    sources = {r["id"]: r["origin"] for r in records}
    if len(sources) != len(records):
        raise ValueError("duplicate document")
    docs = [(r["id"], parse_text(r["text"])) for r in records]
    names = aliases(docs)
    rows = [e for src, doc in docs for e in events(doc, src)]
    types = defaultdict(list)
    for e in rows:
        for x in (e["actor"], e["object"], *[p["target"] for p in e["adjuncts"]]):
            if x:
                x["canonical"] = names.get(x["name"], {}).get("name", x["name"])
        signature = (e["predicate"], bool(e["object"]), tuple(p["via"] for p in e["adjuncts"]))
        types[json.dumps(signature)].append(e)
    schema = {name: {"recurrent": len({e["passage"] for e in group}) > 1,
                     "instances": [e["id"] for e in group]} for name, group in types.items()}
    return {"sources": {r["id"]: digest(r["text"]) for r in records}, "aliases": names,
            "schema": schema, "events": rows, "findings": infer(rows, sources)}


def reopen(old, new):
    """Recompute both graphs before comparing. New aliases can change event identity."""
    changes = {}
    for k, current in new["findings"].items():
        prior = old["findings"].get(k, {}).get("status", "Unknown")
        if prior != current["status"] and prior != "Unknown":
            changes[k] = {"from": prior, "to": current["status"], "proof": current["paths"],
                          "disjoint_conflict": current["disjoint_conflict"]}
    return changes


if __name__ == "__main__":
    print(json.dumps(induce(json.loads(Path(sys.argv[1]).read_text())), indent=2))
