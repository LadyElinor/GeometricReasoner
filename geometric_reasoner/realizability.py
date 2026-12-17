"""Explicit finite-domain joint-realizability check; not an evidence or authority verdict."""
from dataclasses import dataclass
from itertools import product
from math import prod


@dataclass(frozen=True)
class Relation:
    id: str
    left: str
    right: str
    kind: str
    allowed: frozenset[tuple[str, str]]
    source: str


def check(domains, relations, *, max_assignments=100_000):
    """Return a witness, exhaustive conflict, or unknown within a supplied model.

    Domain keys are typed variable IDs (e.g. person:A, essence:A); values
    are caller-declared symbols. Each relation supplies its own allowed pairs.
    No relation is inferred from its label, geometry, or source.
    """
    if type(max_assignments) is not int or max_assignments < 0:
        raise ValueError("max_assignments must be a nonnegative integer")
    ds = {}
    for key, values in domains.items():
        if not isinstance(key, str) or not key or isinstance(values, str):
            raise ValueError("invalid variable or domain")
        values = tuple(values)
        if not values or any(not isinstance(v, str) or not v for v in values):
            raise ValueError("domains must contain nonempty strings")
        if len(values) != len(set(values)):
            raise ValueError("duplicate domain symbol")
        ds[key] = values
    rs = tuple(relations)
    ids = set()
    for r in rs:
        if not isinstance(r, Relation) or not all(
            isinstance(s, str) and s for s in (r.id, r.kind, r.source)
        ):
            raise ValueError("relation requires id, kind and provenance")
        if r.id in ids or r.left not in ds or r.right not in ds:
            raise ValueError("duplicate relation id or unknown endpoint")
        ids.add(r.id)
        if any(a not in ds[r.left] or b not in ds[r.right] for a,b in r.allowed):
            raise ValueError("allowed pair outside endpoint domains")
    # For each unordered endpoint pair, one assignment must satisfy every
    # relation on that pair, respecting orientation and self-identity.
    groups = {}
    for r in rs:
        pair = tuple(sorted({r.left, r.right}))
        groups.setdefault(pair, []).append(r)

    def satisfies(assignment, edges):
        return all((assignment[r.left], assignment[r.right]) in r.allowed for r in edges)

    local_conflicts = []
    for pair, edges in groups.items():
        if not any(satisfies(dict(zip(pair, vals)), edges)
                   for vals in product(*(ds[k] for k in pair))):
            local_conflicts.append([r.id for r in edges])

    total = prod(map(len, ds.values()))
    receipt = {"local_pairwise_feasible": not local_conflicts,
               "local_conflicts": local_conflicts, "total_assignments": total,
               "examined": 0, "witness": None,
               "relations": [{"id": r.id, "kind": r.kind, "source": r.source}
                             for r in rs]}
    keys = tuple(ds)
    for values in product(*(ds[k] for k in keys)):
        if receipt["examined"] == max_assignments:
            break
        receipt["examined"] += 1
        assignment = dict(zip(keys, values))
        if satisfies(assignment, rs):
            return dict(receipt, status="satisfiable", witness=assignment)
    return dict(receipt, status="unsatisfiable" if receipt["examined"] == total
                else "unknown")


def opposite_triangle(values=("0", "1")):
    """Synthetic counterexample. Distinctness is not restricted to binary domains."""
    allowed = frozenset((a,b) for a in values for b in values if a != b)
    domains = {key: values for key in ("A", "B", "C")}
    edges = [Relation(a+b, a, b, "distinct", allowed, "synthetic triangle")
             for a,b in (("A","B"), ("B","C"), ("A","C"))]
    return domains, edges
