"""Replay hand-coded STS-51L evidence. Packet order is analytical."""
import json
from datetime import datetime
from pathlib import Path

from geometric_reasoner import solve

RECORDS = json.loads(Path(__file__).with_suffix(".json").read_text())["records"]
RULES = [
    ("written_go_issued", "basis_sufficient", "launch_acceptable"),
    ("marshall_aware", "chair_contact", "escalation_channel"),
    ("escalation_channel", "chair_to_final_authority", "authority_path"),
    ("authority_path", "review_meeting", "review_path"),
    ("launched", "joint_below_boundary", "cold_launch"),
    ("written_go_issued", "personal_written_objection", "written_go_contested"),
]


def vocabulary(records, rules):
    return sorted({fact.lstrip("-") for r in records.values() for fact in r["facts"]}
                  | {rule[-1] for rule in rules} | {"joint_below_boundary"})


QUERIES = vocabulary(RECORDS, RULES)


def assess(records, duration=None, *, commit=None, rules=RULES, queries=QUERIES):
    """Duration is a hypothetical whole-minute delay from contact to intervention."""
    if duration is not None and (type(duration) is not int or duration < 0):
        raise ValueError("expected nonnegative whole minutes")
    classes = {a for a, _, _ in rules} | {r for _, _, r in rules}
    lines = []
    for key, record in records.items():
        for fact in record["facts"]:
            sign = "not " if fact.startswith("-") else ""
            name = fact.lstrip("-")
            article = "a " if name in classes else ""
            lines.append((key, f"Flight is {sign}{article}{name}"))
    if ("boundary_F" in records.get("chart", {})
            and {"estimate_F", "plus_minus_F"} <= records.get("thermal", {}).keys()):
        thermal = records["thermal"]
        upper = thermal["estimate_F"] + thermal["plus_minus_F"]
        if upper < records["chart"]["boundary_F"]:
            lines.append(("chart+thermal", "Flight is joint_below_boundary"))
    for a, b, result in rules:
        lines.append(("rule", f"If a {a} is {b} then it is a {result}"))
    prefix = "".join(f"{statement}. " for _, statement in lines)
    findings = {}
    for query in queries:
        article = "a " if query in classes else ""
        response = solve(prefix + f"True or false: Flight is {article}{query}.")
        finding = response["finding"]
        findings[query] = {
            "answer": response["answer"], "status": finding["status"],
            "witness": [p["id"] for p in finding["premises"]],
        }

    def supported(key):
        item = findings[key]
        return item["answer"] == "True" and item["status"] == "Supported"

    timing = {"review_window_minutes": None, "fits_review_window": None,
              "halt_before_commit": "Unknown", "assumed_minutes": duration}
    if supported("authority_path") and "call" in records.get("aldrich", {}):
        call = datetime.fromisoformat(records["aldrich"]["call"])
        if commit is not None and duration is not None:
            timing["halt_before_commit"] = (commit - call).total_seconds() >= duration * 60
        if supported("review_path") and "meeting" in records.get("narrative", {}):
            meeting = datetime.fromisoformat(records["narrative"]["meeting"])
            minutes = (meeting - call).total_seconds() / 60
            timing["review_window_minutes"] = minutes
            if duration is not None:
                timing["fits_review_window"] = 0 <= duration <= minutes
    residual = "Unknown"
    if supported("cold_launch") and supported("initial_hold"):
        residual = "Open: account for the risk decision and verify corrective action"
    return {"records": list(records), "findings": findings, "timing": timing,
            "residual": residual, "premises": dict(enumerate(lines, 1))}


def replay():
    cases = {
        "institutional": assess({k: v for k, v in RECORDS.items() if v["packet"] <= 3}),
        "before_notes": assess({k: v for k, v in RECORDS.items() if v["packet"] <= 4}),
        "full": assess(RECORDS),
        "without_review": assess({k: v for k, v in RECORDS.items() if v["family"] != "review"}),
        "without_packet_four": assess({k: v for k, v in RECORDS.items() if v["packet"] != 4}),
        "without_archive": assess({}),
    }
    before, after = (cases[name]["findings"] for name in ("before_notes", "full"))
    changes = {q: [before[q]["status"], after[q]["status"]] for q in QUERIES
               if before[q]["status"] != after[q]["status"]}
    survival = {
        name: [q for q in QUERIES if after[q]["status"] != "Unknown"
               and all(after[q][field] == run["findings"][q][field]
                       for field in ("answer", "status"))]
        for name, run in cases.items() if name.startswith("without_")
    }
    return {"runs": cases, "survives": survival, "reopening": {"added": "boisjoly", "changed": changes,
            "question": "Did Boisjoly personally contest statements in the written go?",
            "acceptability_changed": "launch_acceptable" in changes}}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
