"""Recognize short English relation clauses after an adapter binds participants."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Relation:
    action: str
    positive: bool


# Full matches only. Unsupported qualifications must not silently disappear.
_PATTERNS = [
    ("agree", True, r"(?:i|we) (?:personally )?(?:agree|concur|assent)"),
    ("agree", False, r"(?:i|we) (?:personally )?(?:disagree|dissent|do not (?:agree|concur))"),
    ("affirm", True, r"(?:is|was) (?:(?:therefore|accordingly|hereby|thus) )?(?:affirmed|upheld)"),
    ("affirm", False, r"(?:is|was) (?:not affirmed|not upheld)"),
    ("reverse", True, r"(?:is|was) (?:(?:therefore|accordingly|hereby|thus) )?(?:reversed|overturned)"),
    ("receive", True, r"(?:receives?|received|retrieves?|retrieved|picks? up|picked up)"),
    ("receive", False, r"(?:did|does|do) not (?:receive|retrieve|pick up)"),
    ("discuss", False, r"(?:none of (?:that|this) was|(?:that|this) was not) (?:discussed|raised|mentioned)"),
    ("discuss", True, r"(?:all of )?(?:that|this) was (?:discussed|raised|mentioned)"),
]


def relation(clause):
    """Return a signed relation or None. Scope and speaker are supplied elsewhere."""
    text = " ".join(clause.casefold().split()).removesuffix(".")
    for action, positive, pattern in _PATTERNS:
        if re.fullmatch(pattern, text):
            return Relation(action, positive)
    return None
