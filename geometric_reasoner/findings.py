"""Qualify a raw logical answer using all derivations admitted by the records."""

from collections import defaultdict, deque

from .graph import evidence, propagate, verify_closure


def _signed_groups(trace):
    """Ordinary and two-class property conclusions have the same sign semantics."""
    groups = {}
    for atom in trace:
        if "/" in atom:
            who, kind = atom.split("/")
            negative = who.endswith("!")
            key = f"{who.removesuffix('!')} is a {kind}"
        elif "+" in atom or "-" in atom:
            negative = "-" in atom
            who, prop = atom.split("-" if negative else "+")
            key = f"{who.removesuffix('&')} is {prop}"
        else:
            continue
        groups.setdefault(key, ([], []))[negative].append(atom)
    return {
        key: (sorted(pos), sorted(neg))
        for key, (pos, neg) in groups.items()
        if pos and neg
    }


def _supporting_rules(rules, trace, goals):
    """Traverse all applicable rules backward, including alternative derivations."""
    incoming = defaultdict(list)
    for rule in rules:
        if rule.head in trace and all(atom in trace for atom in rule.body):
            incoming[rule.head].append(rule)
    toward_goal = dict.fromkeys(goals)
    rule_for_line = {}
    pending = deque(goals)
    while pending:
        atom = pending.popleft()
        for rule in incoming[atom]:
            rule_for_line.setdefault(rule.line, rule)
            for parent in rule.body:
                if parent not in toward_goal:
                    toward_goal[parent] = rule
                    pending.append(parent)
    return toward_goal, rule_for_line


def _route(toward_goal, atom):
    """Show how a disputed intermediate claim is used in a conclusion."""
    route = []
    while step := toward_goal[atom]:
        route.append(
            {
                "claim": step.head,
                "requires": list(step.body),
                "premise": step.line or None,
            }
        )
        atom = step.head
    return route


def _path_lines(edges, start, target):
    """Return a chronological witness, including an empty path for a self-edge."""
    parents = {start: None}
    queue = deque([start])
    while queue and target not in parents:
        source = queue.popleft()
        for end, line in edges[source]:
            if end not in parents:
                parents[end] = (source, line)
                queue.append(end)
    if target not in parents:
        return None
    path = []
    while target != start:
        target, line = parents[target]
        path.append(line)
    return path[::-1]


def _components(edges):
    """Find strongly connected components with iterative Kosaraju traversal."""
    seen = set()
    finished = []
    parents = defaultdict(list)
    for node, outgoing in edges.items():
        for neighbour, _ in outgoing:
            parents[neighbour].append(node)
    for start in edges:
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(edges[start]))]
        while stack:
            node, outgoing = stack[-1]
            neighbour = next(outgoing, None)
            if neighbour is None:
                finished.append(node)
                stack.pop()
            elif neighbour[0] not in seen:
                child = neighbour[0]
                seen.add(child)
                stack.append((child, iter(edges[child])))
    component = {}
    for start in reversed(finished):
        if start in component:
            continue
        frontier = [start]
        component[start] = start
        while frontier:
            for parent in parents[frontier.pop()]:
                if parent not in component:
                    component[parent] = start
                    frontier.append(parent)
    return component


def _order_cycles(clauses, active, relation):
    """An edge has a return path exactly when its endpoints share a component."""
    if relation is None:
        return {}, {}
    edges = defaultdict(list)
    entries = {}
    for line in dict.fromkeys(r.line for r in active if r.line):
        clause = clauses[line - 1]
        if clause.kind not in {"ordering", "named_order"}:
            continue
        start, rel, end = clause.args
        if rel == relation:
            entries[line] = (start, end)
            edges[start].append((end, line))
            edges.setdefault(end, [])
    component = _components(edges)
    disputed = {}
    cycle_edges = defaultdict(list)
    for line, (start, end) in entries.items():
        if component[start] == component[end]:
            disputed[line] = (start, end)
            cycle_edges[start].append((end, line))
    return disputed, cycle_edges


def qualify(clauses, q, rules, trace, readout, model):
    """Remove both signs of every dispute simultaneously and rederive from scratch.

    Membership in the reduced least closure is equivalent to the existence of a
    finite derivation avoiding every contested claim and strict-order premise.
    """
    answer, goals, overridden, reason = readout
    finding = {
        "status": answer,
        "text": "",
        "disputes": [],
        "steps": [],
        "premises": [],
    }
    if not goals:
        if reason == "strict order is irreflexive":
            finding.update(
                status="Supported",
                text=f"{answer} follows from strict-order irreflexivity.",
            )
        elif reason == "closed-world default":
            finding.update(
                status="Policy default",
                text=f"The closed-world policy assigns {answer} in the absence of evidence.",
            )
        else:
            finding["text"] = "The supplied premises leave this question unresolved."
        return finding

    contested = _signed_groups(trace)
    order_disputes, cycle_edges = _order_cycles(
        clauses, rules, q.predicate if q.other else None
    )
    all_disputed_atoms = {
        atom for sides in contested.values() for side in sides for atom in side
    }
    if contested or order_disputes:
        relevant_atoms, relevant_lines = _supporting_rules(
            rules, trace, goals + overridden
        )
    else:
        relevant_atoms, relevant_lines = {}, {}
    supporting_disputes = []
    for name, (pos, neg) in sorted(contested.items()):
        if used := relevant_atoms.keys() & set(pos + neg):
            supporting_disputes.append(
                {
                    "claim": name,
                    "for_steps": evidence(trace, pos),
                    "against_steps": evidence(trace, neg),
                    # One shortest use of either sign joins the sources to the conclusion.
                    "uses": min(
                        (_route(relevant_atoms, atom) for atom in sorted(used)), key=len
                    ),
                }
            )
    for line in sorted(relevant_lines.keys() & order_disputes.keys()):
        step = relevant_lines[line]
        usage = [{"claim": step.head, "requires": list(step.body), "premise": line}]
        start, end = order_disputes[line]
        supporting_disputes.append(
            {
                "claim": f"{start} {q.predicate} than {end}",
                "for_premises": [line],
                "against_premises": _path_lines(cycle_edges, end, start),
                "principle": "A strict order cannot contain a cycle.",
                "uses": usage + _route(relevant_atoms, step.head),
            }
        )
    if supporting_disputes:
        uncontested_rules = [
            r
            for r in rules
            if r.head not in all_disputed_atoms and r.line not in order_disputes
        ]
        clean = propagate(uncontested_rules, model)
        verify_closure(uncontested_rules, clean)
    else:
        clean = trace
    clean_goals = [g for g in goals if g in clean]
    if answer == "Conflict":
        status = "Conflict"
        text = (
            "A recorded path violates strict-order irreflexivity."
            if reason == "strict order violates irreflexivity"
            else "The records support both the claim and its opposite."
        )
    elif set(goals) & all_disputed_atoms and overridden:
        status = "Policy override"
        text = f"The benchmark policy selects {answer} by giving the two-class rule precedence over contrary evidence."
    elif clean_goals:
        status = "Supported"
        text = f"A derivation using undisputed premises supports {answer}."
        if supporting_disputes:
            text += " A separate derivation uses disputed evidence."
    else:
        status = "Conditional"
        text = (
            f"Every derivation supporting {answer} uses at least one disputed premise."
        )
    if supporting_disputes:
        text += (
            " Disputed evidence concerns "
            + ", ".join(d["claim"] for d in supporting_disputes)
            + "."
        )
    # Keep the original trace separately. The displayed proof should use a clean
    # route when one exists, even when the original agenda chose a disputed route.
    steps = (
        evidence(clean, clean_goals)
        if status == "Supported"
        else evidence(trace, goals + overridden)
    )
    ids = {s["premise"] for s in steps if s["premise"]}
    for dispute in supporting_disputes:
        for key in ("for_steps", "against_steps", "uses"):
            ids.update(s["premise"] for s in dispute.get(key, []) if s["premise"])
        for key in ("for_premises", "against_premises"):
            ids.update(dispute.get(key, []))
    return {
        "status": status,
        "text": text,
        "disputes": supporting_disputes,
        "steps": steps,
        "premises": [{"id": i, "text": clauses[i - 1].text} for i in sorted(ids)],
    }
