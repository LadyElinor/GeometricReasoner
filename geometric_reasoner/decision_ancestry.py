"""Opt-in dated decision provenance review; all conclusions are report-only."""

from collections import defaultdict
from copy import deepcopy
from datetime import date
import re

from .ancestry import AncestryIndex, record


def day(value):
    if not isinstance(value, str):
        raise ValueError("Expected ISO knowledge date YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Expected ISO knowledge date YYYY-MM-DD")
    return parsed


def prepare(packet):
    """Validate declarations and admit report rows as of a single cutoff."""
    ancestry = packet["ancestry"]
    if not isinstance(ancestry, dict) or set(ancestry) != {"through", "evidence", "control"}:
        raise ValueError("ancestry requires through, evidence and control")
    through = day(ancestry["through"])
    indices = {}
    for axis in ("evidence", "control"):
        if not isinstance(ancestry[axis], list):
            raise ValueError("Expected ancestry record list")
        for raw in ancestry[axis]:
            if not isinstance(raw, dict):
                raise ValueError("Expected ancestry record object")
            day(raw.get("admitted"))
        indices[axis] = AncestryIndex(record(raw) for raw in ancestry[axis])

    admitted, excluded = [], {"later": 0, "unknown": 0}
    for row in packet["reports"]:
        if not isinstance(row, dict) or "admitted" not in row:
            raise ValueError("Dated review requires admitted on every report (date or null)")
        if not isinstance(row.get("origin"), str) or row["origin"] != row["origin"].strip():
            raise ValueError("Ancestry origin IDs must be exact, unpadded strings")
        if "source_ref" in row:
            ref = row["source_ref"]
            if (not isinstance(ref, dict) or set(ref) != {"record_id", "sha256"}
                    or not isinstance(ref["record_id"], str) or not ref["record_id"].strip()
                    or not isinstance(ref["sha256"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", ref["sha256"])):
                raise ValueError("source_ref requires record_id and lowercase SHA-256")
        if row["admitted"] is None:
            excluded["unknown"] += 1
        elif day(row["admitted"]) > through:
            excluded["later"] += 1
        else:
            admitted.append(row)
    return through, indices, admitted, excluded


def axis_summary(traces, positions):
    """Index shared roots without a quadratic table of pairwise comparisons."""
    membership = defaultdict(set)
    for origin, trace in traces.items():
        for root in trace["roots"]:
            membership[root].add(origin)
    unresolved = {o: t["unresolved"] for o, t in traces.items() if t["unresolved"]}
    shared = {r: sorted(os) for r, os in sorted(membership.items()) if len(os) > 1}
    if shared:
        relation = "shared-declared-root"
    elif unresolved or not traces:
        relation = "unresolved"
    elif len(traces) < 2:
        relation = "single-declared-origin"
    else:
        relation = "disjoint-declared-roots"
    return dict(
        distinct_known_root_count=len(membership),
        roots_by_position={p: sorted({r for o in origins for r in traces[o]["roots"]})
                           for p, origins in positions.items()},
        shared_roots=shared,
        unresolved_by_origin=unresolved,
        relation=relation,
        independence_established=False,
        traces=traces,
    )


def withdrawals(traces, positions, label):
    """Remove every report with a known dependency on the selected typed target.

    A report with mixed provenance is excluded as a whole, not apportioned.
    Unknown dependencies cannot prove survival is independent.
    """
    result = {}
    unresolved = {o for o, trace in traces.items() if trace["unresolved"]}
    for kind, field in (("evidence_node", "nodes"), ("evidence_root", "roots")):
        membership = defaultdict(set)
        for origin, trace in traces.items():
            for target in trace[field]:
                membership[target].add(origin)
        tests = {}
        for target, removed in sorted(membership.items()):
            yes = removed & positions["supports"]
            no = removed & positions["opposes"]
            tests[target] = {
                "removed_origins": {"supports": sorted(yes), "opposes": sorted(no)},
                "status": label(len(positions["supports"]) > len(yes),
                                len(positions["opposes"]) > len(no)),
                "unresolved_survivors": sorted(unresolved - removed),
                "independence_established": False,
            }
        result[kind] = tests
    return result


def attach(findings, through, indices, rows, excluded, label):
    """Append diagnostics; do not change a claim's reported stance or identity."""
    by_claim = defaultdict(list)
    for row in rows:
        by_claim[row["claim"]].append(row)
    cache = {axis: {} for axis in indices}
    for key, finding in findings.items():
        positions = {p: set(origins) for p, origins in finding["reports"].items()}
        origins = sorted(positions["supports"] | positions["opposes"])
        axes = {}
        for axis, index in indices.items():
            traces = {}
            for origin in origins:
                if origin not in cache[axis]:
                    cache[axis][origin] = index.trace(origin, through)
                traces[origin] = cache[axis][origin]
            axes[axis] = axis_summary(traces, positions)
        finding["declared_origin_count"] = len(origins)
        finding["ancestry"] = {
            **axes,
            "withdrawals": withdrawals(axes["evidence"]["traces"], positions, label),
            "report_rows": deepcopy(by_claim[key]),
        }
    return {"through": through.isoformat(), "excluded_report_counts": excluded,
            "review_only": True, "independence_established": False,
            "legacy_without_is_direct_label_only": True}
