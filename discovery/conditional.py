"""Candidate modal paths from English syntax. Reads no reference annotations."""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from geometric_reasoner.conditions import applicability, meets_cutoff, remaining_days

from .induce import aliases, children, digest, events, infer, parse_text, span, window

# All offsets refer to the unchanged input, including spaces in a.m. and p.m.
CLOCK = r"(1[0-2]|[1-9])(?::([0-5]\d))?\s*([ap])\.?\s*m\.?"
CUTOFF = re.compile(
    r"\b(on or before|before|prior to|by)\s+"
    rf"(?:{CLOCK},?\s+)?"
    r"(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s+)?$", re.IGNORECASE)
MODES = {"may": "permission", "must": "requirement", "shall": "requirement"}


def local_time(hour, minute, half):
    h = int(hour) % 12 + 12 * (half.lower() == "p")
    return f"{h:02d}:{minute or '00'}"


def cutoffs(row, text):
    bounds = []
    for item in row["times"]:
        if not item["date"]:
            continue
        a, b = item["span"]
        m = CUTOFF.search(text[row["span"][0]:a])
        if not m:
            continue
        cue, hour, minute, half = m.groups()
        clock = local_time(hour, minute, half) if hour else None
        item.update(kind="deadline", cue=cue.lower())
        bounds.append({"date": item["date"], "clock": clock,
                       "inclusive": cue.lower() in ("on or before", "by"),
                       "span": [row["span"][0] + m.start(), b]})
    return bounds


def repair(doc, source):
    """Reconnect a stranded subject + modal to a bare predicate after an aside."""
    # Never mutate the frozen reader's cached parse.
    fixes = []
    for v in doc:
        if v.tag_ != "VB" or v.dep_ != "ROOT" or children(v, "nsubj", "nsubjpass"):
            continue
        if not any(children(c, "mark") for c in children(v, "advcl")):
            continue
        for m in reversed(doc[max(v.sent.start, v.i - 14):v.i]):
            if m.tag_ != "MD":
                continue
            subjects = children(m, "nsubj")
            aside = doc[m.i + 1:v.i]
            if (len(subjects) == 1 and subjects[0].i < m.i and
                    re.fullmatch(r"(?:\w+\s*)?,[^,;?!]+,", aside.text.strip())):
                fixes.append((m.i, subjects[0].i, v.i))
            break
    if not fixes:
        return doc, []
    revised = doc.copy()
    for modal, subject, root in fixes:
        revised[modal].head = revised[root]
        revised[modal].dep_ = "aux"
        revised[subject].head = revised[root]
    return revised, [{"source": source, "span": [doc[s].idx, span(doc[r])[1]],
                      "modal": span(doc[m]), "verb": span(doc[r])} for m, s, r in fixes]


def inverted(v):
    subjects = children(v, "nsubj", "nsubjpass")
    return next((m for m in children(v, "aux") if m.lower_ == "should"
                 and subjects and m.i < subjects[0].i < v.i), None)


def edges(v, index):
    for c in children(v, "advcl"):
        mark = next((x for x in children(c, "mark")
                     if x.lower_ in ("if", "unless", "until", "while", "provided", "when")), None)
        mark = mark or inverted(c)
        if mark:
            yield mark, c
    for p in children(v, "prep"):
        if p.lower_ == "pending":
            yield p, None
    # In coordinated clauses the parser may attach both halves to a reporting verb.
    for parent in ([v, v.head] if v.dep_ == "conj" else [v]):
        for c in children(parent, "ccomp"):
            m = inverted(c)
            if m and c.i < v.i and c.idx in index:
                gap = v.doc[c.i:v.i].text
                if "," in gap and not re.search(r"[;?!]", gap) and not any(
                        t.tag_ == "MD" and t.head != v for t in v.doc[c.i:v.i]):
                    yield m, c


def simple(row, verb):
    """Abstain on dropped complements, qualifiers, pronouns and ambiguous aliases."""
    if not row["actor"] or row["requires"] or row["adjuncts"]:
        return None
    roles = [row["actor"], row["object"]]
    if any(x and (x["shape"] == "PRON" or x["name"] != x["canonical"]) for x in roles):
        return None
    if any(t.dep_ == "det" and t.lower_ not in {"a", "an", "the"} for t in verb.subtree):
        return None
    if any(t != verb and t.dep_ in ("ccomp", "xcomp", "advcl", "relcl", "conj", "acl", "advmod")
           and t.lower_ != "prior" for t in verb.subtree):
        return None
    if any(t.dep_ == "prep" and not any(a <= t.idx < b for a, b in
                                         (d["span"] for d in row["cutoffs"]))
           and not any(t.idx < d["span"][0] <= t.right_edge.idx for d in row["times"])
           for t in verb.subtree):
        return None
    return (row["actor"]["name"], row["predicate"], row["object"] and row["object"]["name"])


def resolve(guard, candidates, bounds, origins):
    yes, no = [], []
    if len(bounds) <= 1:
        for fact in candidates:
            dates = [d for d in fact["times"] if d["kind"] == "time" and d["date"]]
            if bounds:
                clocks = [m for d in fact["times"] if d["cue"] == "at"
                          and (m := re.fullmatch(CLOCK, d["raw"], re.IGNORECASE))]
                clock = local_time(*clocks[0].groups()) if len(clocks) == 1 else None
                # A later occurrence does not disprove a timely one.
                if (len(dates) != 1 or dates[0]["cue"] != "on" or not fact["positive"] or
                        len(fact["times"]) != 1 + int(clock is not None) or
                        meets_cutoff(dates[0]["date"], clock, bounds[0]) is not True):
                    continue
            elif fact["times"]:
                continue
            (yes if fact["positive"] == guard["positive"] else no).append(fact)
    disjoint = any(origins[x["source"]] != origins[y["source"]] and
                   x["passage"] != y["passage"] for x in yes for y in no)
    return {"truth": ("Conflict" if yes and no else "True" if yes else "False" if no else "Unknown"),
            "for": [e["id"] for e in yes], "against": [e["id"] for e in no],
            "separate_origins": disjoint}


def connect(rows, tokens, by_source):
    for e in rows:
        v = tokens[e["id"]]
        if len(e["modals"]) != 1 or e["modals"][0] not in MODES:
            continue
        for cue, c in edges(v, by_source[e["source"]]):
            premise = by_source[e["source"]].get(c.idx) if c is not None else None
            op = cue.lower_ if cue.lower_ in ("unless", "until", "pending", "while") else "requires"
            if premise:
                premise["condition"] = cue.lower_
                if op in ("requires", "unless") and premise["id"] not in e["requires"]:
                    e["requires"].append(premise["id"])
            last = (c if c is not None else cue).right_edge
            end = span(last)[1]
            if premise and cue.idx < v.idx:
                subjects = children(v, "nsubj", "nsubjpass")
                if subjects and c.idx < subjects[0].idx <= last.idx:
                    end = span(v.doc[subjects[0].i - 1])[1]
                # A leading deadline sometimes attaches to the matrix verb.
                for bound in list(e["cutoffs"]):
                    a, b = bound["span"]
                    if c.idx < a < b < v.idx and subjects and b < subjects[0].left_edge.idx:
                        e["cutoffs"].remove(bound)
                        premise["cutoffs"].append(bound)
                        for item in list(e["times"]):
                            if a <= item["span"][0] < b:
                                e["times"].remove(item)
                                premise["times"].append(item)
                        end = max(end, b)
            e["guards"].append({"operator": op, "cue": span(cue),
                                "span": [cue.idx, end],
                                "premise": premise["id"] if premise else None})


def opportunity(row, lookup):
    """Recompute a complete day window from the latest required activation."""
    if row["window"]["fits"] is None or len(row["times"]) != 3:
        return None
    groups = []
    for g in row["guards"]:
        if g["truth"] in ("Unknown", "Conflict"):
            return None
        if g["operator"] == "requires" and g["truth"] == "True":
            dates = [d for k in g["for"] for d in lookup[k]["times"] if d["date"]]
            if dates:
                if any(len(lookup[k]["times"]) != 1 for k in g["for"]):
                    return None
                groups.append([d["date"] for d in dates])
    times = {d["kind"]: d for d in row["times"]}
    return remaining_days(times["start"]["date"], times["deadline"]["date"],
                          int(times["duration"]["raw"].split()[0]), groups)


def construct(records):
    if any(set(r) != {"id", "origin", "text"} or not all(
            isinstance(x, str) and x.strip() for x in r.values()) for r in records):
        raise ValueError("expected id, origin and text")
    origins = {r["id"]: r["origin"] for r in records}
    if len(origins) != len(records):
        raise ValueError("duplicate source")
    texts = {r["id"]: r["text"] for r in records}
    docs = [(s, parse_text(t)) for s, t in texts.items()]
    names = aliases(docs)
    graph = {"sources": {s: digest(t) for s, t in texts.items()}, "aliases": names}
    rows, repairs, tokens = [], [], {}
    by_source = defaultdict(dict)
    for source, original in docs:
        doc, fixes = repair(original, source)
        repairs.extend(fixes)
        index = by_source[source]
        for e in events(doc, source):
            for x in (e["actor"], e["object"], *[p["target"] for p in e["adjuncts"]]):
                if x:
                    x["canonical"] = names.get(x["name"], {}).get("name", x["name"])
            index[e["verb"][0]] = e
            e["cutoffs"] = cutoffs(e, texts[source])
            e["guards"] = []
            rows.append(e)
        for v in doc:
            if v.idx in index:
                tokens[index[v.idx]["id"]] = v
    connect(rows, tokens, by_source)
    facts, lookup, schema = defaultdict(list), {}, defaultdict(list)
    for e in rows:
        e["window"] = window(e["times"])
        lookup[e["id"]] = e
        signature = (e["predicate"], bool(e["object"]), tuple(p["via"] for p in e["adjuncts"]))
        schema[json.dumps(signature)].append(e)
        if not (e["embedded"] or e["modals"] or e["condition"] or e["requires"]):
            k = simple(e, tokens[e["id"]])
            if k:
                facts[k].append(e)
    paths = {}
    for e in rows:
        if not e["guards"]:
            continue
        for g in e["guards"]:
            p = lookup.get(g["premise"])
            candidates = []
            if (p and (not p["modals"] or (p["condition"] == "should" and p["modals"] == ["should"]))
                    and (not p["times"] or p["cutoffs"])):
                candidates = facts.get(simple(p, tokens[p["id"]]), [])
            g.update(resolve(p, candidates, p["cutoffs"] if p else [], origins))
        mode = MODES[e["modals"][0]]
        scoped = not e["embedded"] and None not in e["requires"]
        interval = opportunity(e, lookup) if scoped else None
        paths[e["id"]] = {"interval": interval, "mode": mode, "positive": e["positive"], "scoped": scoped,
                          **applicability(e["guards"], interval and interval["fits"],
                                          scoped=scoped, positive=e["positive"])}
    graph.update(events=rows, repairs=repairs, paths=paths, origins=origins,
                 schema={k: {"instances": [e["id"] for e in group],
                             "recurrent": len({e["passage"] for e in group}) > 1}
                         for k, group in schema.items()}, findings=infer(rows, origins))
    validate_paths(graph, records)
    return graph


def validate_paths(graph, records):
    """Check the provenance of modal edges, local cutoffs and their witnesses."""
    texts = {r["id"]: r["text"] for r in records}
    if (graph["sources"] != {k: digest(t) for k, t in texts.items()}
            or graph["origins"] != {r["id"]: r["origin"] for r in records}):
        raise ValueError("source mismatch")
    rows = {e["id"]: e for e in graph["events"]}
    if set(graph["paths"]) != {k for k, e in rows.items() if e["guards"]}:
        raise ValueError("unanchored path")
    for e in rows.values():
        a, b = e["span"]
        text = texts[e["source"]]
        if (not 0 <= a < b <= len(text) or e["passage"] != digest(text[a:b].casefold())
                or not a <= e["verb"][0] < e["verb"][1] <= b):
            raise ValueError("unanchored event")
        for bound in e["cutoffs"]:
            start, end = bound["span"]
            if not a <= start < end <= b or not any(
                    t["date"] == bound["date"] and t["span"][1] == end for t in e["times"]):
                raise ValueError("unanchored deadline")
        for g in e["guards"]:
            lo, hi = g["span"]
            x, y = g["cue"]
            if not a <= lo == x < y <= hi <= b:
                raise ValueError("unanchored cue")
            p = rows.get(g["premise"])
            if g["premise"] is not None and (
                    not p or p["source"] != e["source"] or not lo <= p["verb"][0] < hi):
                raise ValueError("unanchored prerequisite")
            witnesses = g["for"] + g["against"]
            if not set(witnesses) <= rows.keys() or (witnesses and not p):
                raise ValueError("unanchored witness")
            for k in witnesses:
                fact = rows[k]
                if (fact["modals"] or fact["condition"] or fact["embedded"] or fact["requires"]
                        or fact["predicate"] != p["predicate"]
                        or any((fact[x] and fact[x]["name"]) != (p[x] and p[x]["name"])
                               for x in ("actor", "object"))):
                    raise ValueError("witness mismatch")
            expected = resolve(p, [rows[k] for k in witnesses],
                               p["cutoffs"] if p else [], graph["origins"])
            if any(g[key] != value for key, value in expected.items()):
                raise ValueError("invalid guard proof")
        if e["guards"]:
            path = graph["paths"][e["id"]]
            scoped = not e["embedded"] and None not in e["requires"]
            interval = opportunity(e, rows) if scoped else None
            expected = applicability(e["guards"], interval and interval["fits"],
                                     scoped=scoped, positive=e["positive"])
            if (path["interval"] != interval or path["scoped"] != scoped
                    or path["positive"] != e["positive"] or path["mode"] != MODES[e["modals"][0]]
                    or any(path[k] != v for k, v in expected.items())):
                raise ValueError("invalid modal result")
    for r in graph["repairs"]:
        a, b = r["span"]
        if not 0 <= a < r["modal"][0] < r["verb"][0] < b <= len(texts[r["source"]]):
            raise ValueError("unanchored repair")


def changes(old, new):
    """Compare the same anchored rules after re-induction, including withdrawal."""
    result = {}
    for k in sorted(old["paths"].keys() | new["paths"].keys()):
        source = k.rsplit(":", 1)[0]
        if source in old["sources"] and source in new["sources"] and (
                old["sources"][source] != new["sources"][source]):
            raise ValueError("changed text under an existing source ID")
        before, after = old["paths"].get(k), new["paths"].get(k)
        if before != after:
            result[k] = {"before": before, "after": after, "reopened": bool(
                before and after and before["status"] == "Active" and after["status"] == "Conflict"
                and any(g["separate_origins"] for e in new["events"] if e["id"] == k
                        for g in e["guards"]))}
    return result


if __name__ == "__main__":
    print(json.dumps(construct(json.loads(Path(sys.argv[1]).read_text())), indent=2))
