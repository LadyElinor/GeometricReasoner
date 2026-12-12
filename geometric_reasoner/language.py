"""Parse the complete controlled input. No skipping unknown clauses."""

import re
from dataclasses import dataclass

from .graph import Rule

WORD = r"([A-Za-z][A-Za-z0-9_]*)"
REL = r"(bigger|taller|faster|older|heavier)"
NEG = r"(not )?"


@dataclass(frozen=True)
class Question:
    subject: str
    predicate: str
    negative: bool
    other: str | None = None


@dataclass(frozen=True)
class Clause:
    text: str
    kind: str
    args: tuple[str, ...]


def _singular(word: str) -> str:
    # The controlled grammar uses regular plurals and -us -> -uses.
    if not word.endswith("s") or len(word) < 2:
        raise ValueError(f"expected a regular plural, got {word!r}")
    return word[:-2] if word.endswith("uses") else word[:-1]


def _parse_clause(text: str) -> Clause:
    def clause(kind, *args):
        return Clause(text, kind, tuple(args))

    def match(pattern):
        return re.fullmatch(pattern, text.lower())

    if m := match(
        rf"every thing that is both an? {WORD} and an? {WORD} is {NEG}{WORD}"
    ):
        return clause("joint", m[1], m[2], "-" if m[3] else "+", m[4])
    if m := match(rf"things that are both {WORD} and {WORD} are {NEG}{WORD}"):
        return clause(
            "joint", _singular(m[1]), _singular(m[2]), "-" if m[3] else "+", m[4]
        )
    if m := match(rf"if an? {WORD} is {WORD} then it is an? {WORD}"):
        return clause("guard", m[1], m[2], m[3])
    if m := match(rf"every {WORD} {WORD} is an? {WORD}"):
        return clause("guard", m[2], m[1], m[3])
    if m := match(rf"(?:every|each) {WORD} is not an? {WORD}"):
        return clause("excluded", m[1], m[2])
    if m := match(rf"(?:every|each) {WORD} is an? {WORD}"):
        return clause("subtype", m[1], m[2])
    if m := match(rf"(?:every|each) {WORD} is {NEG}{WORD}"):
        return clause("property", m[1], "-" if m[2] else "+", m[3])
    if m := match(rf"{WORD} are {REL} than {WORD}"):
        return clause("ordering", _singular(m[1]), m[2], _singular(m[3]))
    if m := match(rf"{WORD} is {REL} than {WORD}"):
        return clause("named_order", m[1], m[2], m[3])
    if m := match(rf"{WORD} are {NEG}{WORD}"):
        # Adjectives such as "nervous" and "harmless" are not plural types.
        if not m[2] and m[3].endswith("s") and not m[3].endswith(("us", "ss", "is")):
            return clause("subtype", _singular(m[1]), _singular(m[3]))
        return clause("property", _singular(m[1]), "-" if m[2] else "+", m[3])
    if m := match(rf"{WORD} is not an? {WORD}"):
        return clause("nonmember", m[1], m[2])
    if m := match(rf"{WORD} is an? {WORD}"):
        return clause("member", m[1], m[2])
    if m := match(rf"{WORD} is {NEG}{WORD}"):
        return clause("fact", m[1], "-" if m[2] else "+", m[3])
    raise ValueError(f"unsupported premise: {text!r}")


def parse(prompt: str) -> tuple[list[Clause], Question]:
    if not isinstance(prompt, str):
        raise ValueError("a text question is required")
    pieces = " ".join(prompt.split()).removesuffix(".").split(".")
    question = pieces.pop().strip().lower()
    if m := re.fullmatch(rf"true or false: {WORD} is {NEG}{REL} than {WORD}", question):
        q = Question(m[1], m[3], bool(m[2]), m[4])
    elif m := re.fullmatch(rf"true or false: {WORD} is {NEG}{WORD}", question):
        q = Question(m[1], m[3], bool(m[2]))
    elif m := re.fullmatch(rf"true or false: {WORD} is {NEG}an? {WORD}", question):
        q = Question(m[1], "/" + m[3], bool(m[2]))
    else:
        raise ValueError(
            "end with 'True or false: NAME is [not] PROPERTY.' or a supported comparison"
        )
    return [_parse_clause(s.strip()) for s in pieces], q


def compile_rules(clauses: list[Clause], q: Question) -> list[Rule]:
    """Ground the unary templates at the queried people. Keep predicate signs distinct."""
    rules = []
    people = sorted({q.subject, q.other} - {None})
    for who in people:
        for i, clause in enumerate(clauses, 1):
            a = clause.args
            match clause.kind:
                case "member" if a[0] == who:
                    rules.append(Rule(f"{who}/{a[1]}", (), i))
                case "nonmember" if a[0] == who:
                    rules.append(Rule(f"{who}!/{a[1]}", (), i))
                case "excluded":
                    rules.append(Rule(f"{who}!/{a[1]}", (f"{who}/{a[0]}",), i))
                case "fact" if a[0] == who:
                    rules.append(Rule(who + a[1] + a[2], (), i))
                case "subtype":
                    rules.append(Rule(f"{who}/{a[1]}", (f"{who}/{a[0]}",), i))
                case "guard":
                    for tag in ("+", "&+"):
                        rules.append(
                            Rule(
                                f"{who}/{a[2]}", (f"{who}/{a[0]}", who + tag + a[1]), i
                            )
                        )
                case "property":
                    rules.append(Rule(who + a[1] + a[2], (f"{who}/{a[0]}",), i))
                case "joint":
                    # A two-class conclusion is kept separately for the optional
                    # benchmark readout. Subjects still must satisfy both premises.
                    rules.append(
                        Rule(
                            who + "&" + a[2] + a[3],
                            (f"{who}/{a[0]}", f"{who}/{a[1]}"),
                            i,
                        )
                    )
    if q.other is None:
        return rules
    edges = [
        (i, c)
        for i, c in enumerate(clauses, 1)
        if c.kind in {"ordering", "named_order"} and c.args[1] == q.predicate
    ]
    if len({c.kind for _, c in edges}) > 1:
        raise ValueError("use either named or class comparisons for one relation")
    # Distinguish positive-length reachability from the start node. Search both ways.
    for who in people:
        for i, c in edges:
            start, rel, end = c.args
            reached = f"{who}>{rel}>{end}"
            if c.kind == "ordering":
                rules.append(Rule(reached, (f"{who}/{start}",), i))
                for target in people:
                    rules.append(
                        Rule(f"{who}:{rel}:{target}", (reached, f"{target}/{end}"))
                    )
            else:
                if who == start:
                    rules.append(Rule(reached, (), i))
                if end in people:
                    rules.append(Rule(f"{who}:{rel}:{end}", (reached,)))
            rules.append(Rule(reached, (f"{who}>{rel}>{start}",), i))
    return rules
