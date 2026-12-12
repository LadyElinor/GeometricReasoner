"""Four outcomes, explicit label policies, evidence and premise interventions."""

from hashlib import sha256

from .findings import qualify
from .graph import evidence, propagate, verify_closure
from .language import Question, compile_rules, parse
from .model import Model, default_model


def _read(q: Question, trace, policy):
    positive, negative, override = [], [], []
    if q.other is not None:
        cycles = sorted(
            {f"{name}:{q.predicate}:{name}" for name in (q.subject, q.other)}
            & trace.keys()
        )
        if cycles:
            return "Conflict", cycles, [], "strict order violates irreflexivity"
        if q.subject == q.other:
            return (
                ("True" if q.negative else "False"),
                [],
                [],
                "strict order is irreflexive",
            )
        positive = [f"{q.subject}:{q.predicate}:{q.other}"]
        negative = [f"{q.other}:{q.predicate}:{q.subject}"]
    elif q.predicate.startswith("/"):
        positive = [q.subject + q.predicate]
        negative = [q.subject + "!" + q.predicate]
    else:
        ordinary = [q.subject + s + q.predicate for s in ("+", "-")]
        specific = [q.subject + "&" + s + q.predicate for s in ("+", "-")]
        if policy == "minibench" and any(x in trace for x in specific):
            override = [x for x in ordinary if x in trace]
        else:
            positive.append(ordinary[0])
            negative.append(ordinary[1])
        positive.append(specific[0])
        negative.append(specific[1])
    pos = [x for x in positive if x in trace]
    neg = [x for x in negative if x in trace]
    if pos and neg:
        return "Conflict", pos + neg, override, "both directions have support"
    if pos or neg:
        return str(bool(pos) != q.negative), pos + neg, override, "supported"
    if policy == "minibench":
        return str(q.negative), [], [], "closed-world default"
    return "Unknown", [], [], "no derivation for either direction"


def solve(
    prompt: str,
    *,
    policy: str = "open",
    investigate: bool = False,
    model: Model | None = None,
) -> dict:
    """Answer a controlled question. Unsupported language raises ValueError."""
    if policy not in ("open", "minibench"):
        raise ValueError("choose open or minibench")
    model = model or default_model()
    clauses, q = parse(prompt)
    rules = compile_rules(clauses, q)

    def run(active):
        trace = propagate(active, model)
        verify_closure(active, trace)
        return _read(q, trace, policy), trace

    readout, trace = run(rules)
    answer, goals, override, reason = readout
    finding = qualify(clauses, q, rules, trace, readout, model)
    steps = evidence(trace, goals + override)
    used = sorted({s["premise"] for s in steps if s["premise"]})
    result = {
        "finding": finding,
        "answer": answer,
        "policy": policy,
        "reason": reason,
        "goals": goals,
        "overridden": override,
        "steps": steps,
        "premises": [{"id": i, "text": clauses[i - 1].text} for i in used],
        "input_sha256": sha256(prompt.encode()).hexdigest(),
        "model_sha256": model.digest,
        "closure_size": len(trace),
    }
    if answer == "Unknown":
        result["inquiry"] = (
            "Supply a path between the two subjects for this relation."
            if q.other
            else "Supply a fact or rule linking the subject to the claim or its opposite."
        )
    if answer == "Conflict":
        result["inquiry"] = "Resolve the conflicting premises before using the label."
    if finding["status"] == "Conditional":
        result["inquiry"] = (
            "Resolve the disputed evidence or supply an independent derivation."
        )
    if investigate:
        # Remove the premise across every grounding and recompute from scratch.
        changes = []
        finding_changes = []
        for line in range(1, len(clauses) + 1):
            remaining = [r for r in rules if r.line != line]
            new_readout, new_trace = run(remaining)
            new = new_readout[0]
            reduced = qualify(clauses, q, remaining, new_trace, new_readout, model)
            if (new, reduced["status"]) != (answer, finding["status"]):
                finding_changes.append(
                    {
                        "premise": line,
                        "text": clauses[line - 1].text,
                        "without_answer": new,
                        "without_status": reduced["status"],
                    }
                )
            if new != answer:
                changes.append(
                    {"premise": line, "text": clauses[line - 1].text, "without": new}
                )
        result["changes_on_removal"] = changes
        result["finding_changes_on_removal"] = finding_changes
    return result
