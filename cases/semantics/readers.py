"""Keep document-specific speaker and object boundaries outside the relation reader."""
import re

from geometric_reasoner.relations import Relation, relation

from ..extraction.extract import extract
from ..pentagon.extract import observations


def legal(pages):
    # Replace the old literal probes entirely, including when the new reader abstains.
    replace = {"burden_unmet", "affirms_dc", "reverses_second"}
    hits = [h for h in observations(pages)
            if h["role"] != "per_curiam" or h["predicate"] not in replace]
    if len(pages.get("court", [])) < 2:
        return hits
    text = pages["court"][1].split("So ordered.")[0]
    probes = [
        ("burden_unmet", "agree", r"Government had not met that burden\. (We [^.]{1,45})\."),
        ("affirms_dc", "affirm", r"District of Columbia Circuit (is [^.]{1,50})\."),
        ("reverses_second", "reverse", r"Second Circuit (is [^.]{1,50}?) and the case"),
    ]
    for key, action, pattern in probes:
        m = re.search(pattern, text, re.I)
        if m and relation(m[1]) == Relation(action, True):
            hits.append({"role": "per_curiam", "source": "court", "page": 2,
                         "predicate": key, "value": True, "span": list(m.span())})
    return hits


def engineering(texts):
    replace = {"written_go_received_ksc", "-dispute_relayed_on_call"}
    hits = [h for h in extract(texts) if h["key"] not in replace and (
        h["record"] != "boisjoly" or h["key"] == "initial_hold")]
    by_key = {(h["record"], h["key"]): h["spans"] for h in hits}

    def add(role, key, spans, interpreted=False):
        hits.append({"record": role, "key": key, "value": True, "spans": spans,
                     "interpretation": interpreted})

    fax = by_key.get(("narrative", "written_go_issued"))
    if fax:
        file, _, end = fax[-1]
        m = re.compile(r"McDonald ([^.]{1,38}?) (?:the )?fax at KSC\b", re.I).search(texts[file], end)
        if m and m.start() - end <= 20:
            rel = relation(m[1])
            if rel and rel.action == "receive":
                sign = "" if rel.positive else "-"
                add("narrative", sign + "written_go_received_ksc", [*fax, [file, *m.span()]])

    call = by_key.get(("aldrich", "call"))
    if call:
        file, _, end = call[-1]
        m = re.compile(r"concerns expressed by Thiokol.{0,220}recommended against launch"
                       r".{0,270}MR\. ALDRICH\s*:\s*([^,.]{1,45})[,\.]", re.I).search(texts[file], end)
        if m and m.start() - end < 1500:
            rel = relation(m[1])
            if rel and rel.action == "discuss":
                sign = "" if rel.positive else "-"
                add("aldrich", sign + "dispute_relayed_on_call", [*call, [file, *m.span()]])

    for file in ("v4p684a.jpg", "v4p684b.jpg"):
        m = re.search(r"\b(I (?:personally )?[^.]{1,24}?) with some of the statements made in "
                      r"Joe [KR]ilminster.s written summary stating that .{0,50}okay to fly",
                      texts.get(file, ""), re.I)
        if m and relation(m[1]) == Relation("agree", False):
            spans = [[file, *m.span()]]
            add("boisjoly", "personal_written_objection", spans)
            add("boisjoly", "continuing_dissent", spans)
            delay = by_key.get(("boisjoly", "initial_hold"))
            if delay:
                add("boisjoly", "-basis_sufficient", spans + delay, True)
    return hits
