"""Add optional annotation witnesses after ranking, without changing pair selection."""

from ..attribution import explain
from ..guarded import review_graph, trim_possessives
from ..participants import resolve


def guarded_mentions(graph, entries, decisions):
    """Prevent the old singleton expansion leaking through a role or pronoun."""
    mentions, links = {}, {}
    for key, item in graph["mentions"].items():
        decision = decisions.get(key)
        if decision:
            via = (
                decision["options"][0]["via"]
                if decision["basis"] == "context"
                else None
            )
            link = {"key": decision["key"], "basis": decision["basis"], "via": via}
        elif item["kind"] in ("pronoun", "role") and item["via"] in decisions:
            target = decisions[item["via"]]["key"]
            link = {
                "key": target if target.startswith("name:") else None,
                "basis": item["kind"],
                "via": item["via"],
            }
        else:
            link = {"key": None, "basis": "unresolved", "via": None}
        chosen = link["key"] or ""
        person = chosen[5:] if chosen.startswith("name:") else None
        mentions[key] = {**item, "person": person, "via": link["via"]}
        links[key] = link
    # Header spans and repeated detections can be absent in the grammatical parse.
    for key, entry in entries.items():
        if key not in mentions:
            mentions[key] = {
                "id": key,
                "source": entry["source"],
                "span": entry["span"],
                "kind": "display" if "header" in entry else "repeat",
                "person": None,
                "via": None,
            }
            links[key] = {
                "key": decisions[key]["key"],
                "basis": decisions[key]["basis"],
                "via": None,
            }
    return {**graph, "mentions": mentions, "review_links": links}


def with_attribution(pairs, texts, origins, *, identity=False):
    graph = resolve(
        [{"id": k, "origin": origins[k], "text": v} for k, v in texts.items()]
    )

    if identity:
        graph = trim_possessives(graph, texts)
        result = review_graph(graph, texts)
        entries, dates, decisions = (
            result["mentions"],
            result["dates"],
            result["decisions"],
        )
        graph = guarded_mentions(graph, entries, decisions)

    def side(event):
        evidence = explain(graph, event)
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
                decision = decisions[key]
                support[key]["identity"] = {
                    **decision,
                    "date": dates[item["source"]],
                    "position": entries[key]["position"],
                    "given": entries[key].get("given"),
                    "title": entries[key].get("title"),
                    "heading": entries[key].get("heading"),
                }
                pending.extend(decision.get("possible_variants", []))
                for option in decision.get("options", []):
                    pending.append(option["via"])
                    for left, right in option["cues"].get("neighbors", []):
                        pending.extend((left, right))
        return {**event, "attribution": {**evidence, "mentions": support}}

    return [
        {**pair, "left": side(pair["left"]), "right": side(pair["right"])}
        for pair in pairs
    ]
