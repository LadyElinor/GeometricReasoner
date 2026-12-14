"""Add optional annotation witnesses after ranking, without changing pair selection."""

from ..attribution import explain
from ..identity import decide, prepare
from ..participants import resolve


def with_attribution(pairs, texts, origins, *, identity=False):
    graph = resolve([{"id": k, "origin": origins[k], "text": v} for k, v in texts.items()])

    if identity:
        entries, dates = prepare(graph, texts)
        decisions = decide(entries, dates)

    def side(event):
        evidence = explain(graph, event)
        # The first reader and the review index can use different name evidence.
        # Include the entire support chain for both, even outside the ranked pair.
        pending = list(evidence["mentions"])
        support = {}
        while pending:
            key = pending.pop()
            if key in support:
                continue
            item = graph["mentions"][key]
            link = graph["review_links"][key]
            support[key] = {**item, "review_link": link}
            pending.extend(x for x in (item["via"], link["via"]) if x)
            if identity and key in decisions:
                result = decisions[key]
                support[key]["identity"] = {**result, "date": dates[item["source"]],
                                            "position": entries[key]["position"],
                                            "given": entries[key].get("given")}
                for option in result.get("options", []):
                    pending.append(option["via"])
                    for left, right in option["cues"].get("neighbors", []):
                        pending.extend((left, right))
        return {**event, "attribution": {**evidence, "mentions": support}}

    return [{**pair, "left": side(pair["left"]), "right": side(pair["right"])} for pair in pairs]
