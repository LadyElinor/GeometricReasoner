"""Add optional annotation witnesses after ranking, without changing pair selection."""

from ..attribution import explain
from ..participants import resolve


def with_attribution(pairs, texts, origins):
    graph = resolve([{"id": k, "origin": origins[k], "text": v} for k, v in texts.items()])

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
        return {**event, "attribution": {**evidence, "mentions": support}}

    return [{**pair, "left": side(pair["left"]), "right": side(pair["right"])} for pair in pairs]
