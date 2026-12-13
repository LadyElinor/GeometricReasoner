"""Source-scoped paths. Proof of a disposition requires the Court's own text."""
from datetime import date

from geometric_reasoner import solve

CLASSES = {
    "government": {"usbrief"}, "newspapers": {"nytbrief", "wpbrief"},
    "amici": {"amicibrief"}, "oral": {"argument"}, "lower": {"second", "dc"},
    "supreme": {"reporter", "per_curiam", "stewart", "white"},
    "archive": {"study", "nara", "release"},
}

# Right side is a property tied to the speaker. A concurrence cannot fill a
# per curiam premise. "documented" is the seed class, not a finding of truth.
RULES = [
    ("documented", "per_curiam_heavy_burden", "standard"),
    ("standard", "per_curiam_burden_unmet", "failed_showing"),
    ("failed_showing", "per_curiam_reverses_second", "reversal"),
    ("reversal", "per_curiam_remands_times", "times_result"),
    ("failed_showing", "per_curiam_affirms_dc", "post_result"),
    ("times_result", "second_times_remand", "times_path"),
    ("post_result", "dc_post_denial_affirmed", "post_path"),
    ("documented", "per_curiam_vacates_stays_entered", "stay_vacatur"),
    ("documented", "usbrief_predicts_grave_danger", "government_forecast"),
    ("documented", "nytbrief_attributes_past_prejudice_claim", "past_harm_alleged"),
    ("documented", "argument_post_challenges_harm_showing", "showing_challenged"),
    ("documented", "white_expects_public_damage", "white_forecast"),
    ("documented", "study_part_one_declassification_year", "sample_available"),
    ("sample_available", "nara_complete_report_available", "comparison_reopened"),
    # Reserved for separately verified outcome evidence. No brief, opinion or
    # declassification event supplies it. Neither sign follows from silence.
    ("documented", "outcome_verified_injury", "actual_harm"),
    ("documented", "outcome_verified_absence", "absence"),
]
OUTPUTS = ("times_result", "post_result", "times_path", "post_path", "stay_vacatur",
           "government_forecast", "past_harm_alleged", "showing_challenged", "white_forecast",
           "comparison_reopened", "actual_harm")


def timeline(hits):
    dates = {}
    for h in hits:
        if isinstance(h["value"], str):
            event = h["predicate"].removeprefix("reports_")
            dates.setdefault(event, set()).add(h["value"])

    def elapsed(a, b):
        if len(dates.get(a, ())) != 1 or len(dates.get(b, ())) != 1:
            return None
        delta = date.fromisoformat(next(iter(dates[b]))) - date.fromisoformat(next(iter(dates[a])))
        return delta.days if delta.days >= 0 else None

    return {"conflicting_dates": {k: sorted(v) for k, v in dates.items() if len(v) > 1},
            "publication_to_decision": elapsed("times_series_start", "decision_date"),
            "suit_to_decision": elapsed("sues_times", "decision_date"),
            "argument_to_decision": elapsed("argument_date", "decision_date"),
            "stay_entry_to_decision": elapsed("vacates_stays_entered", "decision_date")}


def reason(hits):
    facts = [h["role"] + "_" + h["predicate"] for h in hits if h["value"] is not False]
    premises = ["Case is a documented"] + ["Case is " + f for f in facts]
    premises.extend(f"If a {a} is {b} then it is a {output}" for a, b, output in RULES)
    premises.append("Every absence is not a actual_harm")
    prefix = ". ".join(premises) + ". "
    answers, witnesses = {}, {}
    for q in OUTPUTS:
        result = solve(prefix + "True or false: Case is a " + q + ".")
        answers[q] = result["answer"]
        witnesses[q] = [facts[p["id"] - 2] for p in result["finding"]["premises"]
                        if 2 <= p["id"] <= len(facts) + 1]
    return {"answers": answers, "witnesses": witnesses, "days": timeline(hits)}


def withdraw(hits):
    groups = {**CLASSES, "all_courts": CLASSES["lower"] | CLASSES["supreme"],
              "per_curiam_only": {"per_curiam"}, "all_records": set().union(*CLASSES.values())}
    return {name: reason([h for h in hits if h["role"] not in omitted])["answers"]
            for name, omitted in groups.items()}
