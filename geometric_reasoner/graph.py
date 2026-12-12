"""Monotone propagation on grounded hyperedges, with a checkable derivation."""

from collections import defaultdict, deque
from dataclasses import dataclass

from .model import Model


@dataclass(frozen=True, slots=True)
class Rule:
    head: str
    body: tuple[str, ...] = ()
    line: int = 0  # zero denotes an inference from the semantics of the question

    def __post_init__(self):
        if len(self.body) > 2:
            raise ValueError("split longer conjunctions into binary rules")


def propagate(rules: list[Rule], model: Model) -> dict[str, Rule]:
    """One activation per node. Duplicate body slots each send one message."""
    waiting = defaultdict(list)
    counts = [0] * len(rules)
    trace = {}
    queue = deque()
    for index, r in enumerate(rules):
        if not r.body and r.head not in trace:
            trace[r.head] = r
            queue.append(r.head)
        for parent in r.body:
            waiting[parent].append(index)
    while queue:
        for index in waiting[queue.popleft()]:
            r = rules[index]
            counts[index] += 1
            if r.head not in trace and model.fires(counts[index], len(r.body)):
                trace[r.head] = r
                queue.append(r.head)
    return trace


def verify_closure(rules: list[Rule], trace: dict[str, Rule]) -> None:
    """Check a derivation in order, then check every implication for saturation.

    The first check excludes unsupported cycles. The second excludes omitted facts.
    This checker uses no learned coefficients or agenda state.
    """
    allowed = set(rules)
    known = set()
    for atom, r in trace.items():
        if atom != r.head or r not in allowed or not known.issuperset(r.body):
            raise ValueError(f"unjustified deduction: {atom}")
        known.add(atom)
    for r in rules:
        if r.head not in known and known.issuperset(r.body):
            raise ValueError(f"incomplete derivation: {r.head}")


def evidence(trace: dict[str, Rule], goals: list[str]) -> list[dict]:
    pending = list(goals)
    needed = set()
    while pending:
        item = pending.pop()
        if item not in needed:
            needed.add(item)
            pending.extend(trace[item].body)
    return [
        {"claim": atom, "requires": list(r.body), "premise": r.line or None}
        for atom, r in trace.items()
        if atom in needed
    ]
