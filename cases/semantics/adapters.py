"""Bind the document readers' vocabulary to case-local participants and claims."""

# Each frame is [kind, actor, relation, target]. A role identifies the source
# reporting the frame. It need not be the actor described in the report.
CONTESTED = [
    ["evidence", "$decision", "contested by", "$critic"],
    ["disposition", "$issuer", "issue", "$decision"],
    ["assertion", "$critic", "contest", "$decision"],
]

FLIGHT = {
    "initial_hold": ["disposition", "Thiokol", "recommend delay", "51-L"],
    "basis_sufficient": ["evidence", "temperature data", "justify", "proceeding below experience"],
    "marshall_aware": ["evidence", "Marshall", "aware of", "seal concern"],
    "oral_go_heard": ["evidence", "Lovingood", "heard", "oral recommendation"],
    "written_go_issued": ["disposition", "Thiokol", "issue", "written recommendation"],
    "written_go_received_ksc": ["outcome", "McDonald", "receive", "fax at Kennedy"],
    "prediction_inconclusive": ["assertion", "Thiokol", "questions predictability", "blow-by"],
    "continuing_dissent": ["assertion", "engineers", "contest", "reversal"],
    "personal_written_objection": ["assertion", "Boisjoly", "contest", "written recommendation"],
    "chair_contact": ["outcome", "Marshall managers", "call", "Aldrich"],
    "chair_to_final_authority": ["authority", "Aldrich", "refer decision to", "Moore when present"],
    "dispute_relayed_on_call": ["outcome", "Marshall managers", "discuss", "dispute on call"],
    "review_meeting": ["outcome", "mission management", "meet", "morning review"],
    "launch_poll_go": ["disposition", "launch team", "approve", "51-L"],
    "launched": ["outcome", "51-L", "begin", "flight"],
    "boundary_F": ["evidence", "Thiokol", "experience boundary", "degrees F"],
    "estimate_F": ["evidence", "Commission", "joint estimate", "degrees F"],
    "plus_minus_F": ["evidence", "Commission", "joint uncertainty", "degrees F"],
    "joint_below_boundary": ["evidence", "joint upper estimate", "below", "experience boundary"],
    "call": ["time", "Marshall managers", "call", "Aldrich"],
    "meeting": ["time", "mission management", "meet", "morning review"],
    "liftoff": ["time", "51-L", "begin", "flight"],
    "remedy_verified": ["outcome", "independent reviewer", "verify", "corrective action"],
    "commit": ["time", "launch control", "last opportunity", "halt"],
    "launch_acceptable": ["evidence", "recommendation", "justified by", "temperature data"],
    "escalation_channel": ["evidence", "aware managers", "can contact", "chair"],
    "authority_path": ["evidence", "aware managers", "have route to", "decision authority"],
    "review_path": ["evidence", "authority route", "has opportunity", "morning review"],
    "cold_launch": ["evidence", "51-L", "launched below", "experience boundary"],
    "written_go_contested": ["evidence", "written recommendation", "contested by", "Boisjoly"],
}


def flight(hits):
    records = []
    for hit in hits:
        k, value = hit["key"], hit["value"]
        records.append({"claim": k.lstrip("-"), "positive": not k.startswith("-"),
                        "role": hit["record"], "source": hit["spans"][0][0],
                        "spans": hit["spans"], "interpretation": hit["interpretation"],
                        **({} if value is True else {"value": value})})
    return {
        "claims": FLIGHT, "records": records,
        "issuers": {"remedy_verified": ["outcome"], "chair_to_final_authority": ["aldrich"], "launched": ["operations"],
                    "launch_poll_go": ["operations"], "written_go_received_ksc": ["narrative"],
                    "written_go_issued": ["signed", "narrative"]},
        "follow_up": {"corrective_action": {"requires": ["initial_hold", "cold_launch"],
                                             "outcome": "remedy_verified"}},
        "bounds": [["joint_below_boundary", "estimate_F", "plus_minus_F", "boundary_F"]],
        "templates": [CONTESTED],
        "rules": [
            ["launch_acceptable", "written_go_issued", "basis_sufficient"],
            ["escalation_channel", "marshall_aware", "chair_contact"],
            ["authority_path", "escalation_channel", "chair_to_final_authority"],
            ["review_path", "authority_path", "review_meeting"],
            ["cold_launch", "launched", "joint_below_boundary"],
        ],
        "windows": {
            "review": {"start": "call", "end": "meeting", "unit": "minutes",
                       "requires": ["review_path"]},
            "halt": {"start": "call", "end": "commit", "unit": "minutes",
                     "requires": ["authority_path"]},
        },
    }


COURT = {
    "sues_times": ["disposition", "US", "file suit", "Times"],
    "seeks_times_tro": ["assertion", "US", "request temporary order", "Times"],
    "times_tro": ["disposition", "SDNY", "enter temporary order", "Times"],
    "times_pi_denied": ["disposition", "SDNY", "deny injunction", "Times"],
    "seeks_both_restraints": ["assertion", "US", "seek restraint", "both newspapers"],
    "narrows_request": ["disposition", "US", "narrow", "request"],
    "government_forecast": ["assertion", "US", "predict", "grave danger"],
    "times_series_start": ["outcome", "Times", "start publication", "series"],
    "challenges_remand": ["assertion", "Times", "contest", "Times remand"],
    "past_harm_alleged": ["assertion", "defense counsel via Times", "allege", "past injury"],
    "post_series_start": ["outcome", "Post", "start publication", "series"],
    "seeks_post_tro": ["assertion", "US", "request temporary order", "Post"],
    "post_tro_denied": ["disposition", "DDC", "deny temporary order", "Post"],
    "asks_affirmance": ["assertion", "Post", "request", "affirmance"],
    "congressional_amici": ["evidence", "amici", "number of", "congressional signers"],
    "opposes_advance_censorship": ["assertion", "amici", "oppose", "advance censorship"],
    "argument_date": ["time", "Supreme Court", "hear", "argument"],
    "showing_challenged": ["assertion", "Post", "challenge", "showing of harm"],
    "times_remand": ["disposition", "Second Circuit", "issue", "Times remand"],
    "remand_contested": ["evidence", "Times remand", "contested by", "Times"],
    "limited_stay_continues": ["disposition", "Second Circuit", "continue", "limited stay"],
    "post_denial_affirmed": ["disposition", "DC Circuit", "affirm denial", "Post"],
    "decision_date": ["time", "Supreme Court", "decide", "both cases"],
    "heavy_burden": ["authority", "Supreme Court", "impose burden on", "US"],
    "burden_unmet": ["disposition", "Supreme Court", "find burden unmet", "US"],
    "white_burden": ["assertion", "White", "find burden unmet", "US"],
    "affirms_dc": ["disposition", "Supreme Court", "affirm", "DC Circuit"],
    "reverses_second": ["disposition", "Supreme Court", "reverse", "Second Circuit"],
    "remands_times": ["disposition", "Supreme Court", "remand", "Times"],
    "stay_vacatur": ["disposition", "Supreme Court", "vacate", "stays"],
    "stay_entry": ["time", "Supreme Court", "enter", "stays"],
    "declines_to_find_certain_damage": ["assertion", "Stewart", "withhold certainty", "damage"],
    "white_forecast": ["assertion", "White", "predict", "public damage"],
    "part_one_declassification_year": ["evidence", "Part I", "marked declassified", "year"],
    "announces_release_for": ["time", "National Archives", "plan", "release"],
    "complete_report_available": ["outcome", "National Archives", "provide", "complete report"],
    "actual_harm": ["outcome", "publication", "cause", "national security injury"],
    "comparison_reopened": ["evidence", "release", "permits", "document comparison"],
    "failed_showing": ["evidence", "US", "fails", "restraint standard"],
    "reversal": ["evidence", "Times", "has", "reversal on inadequate showing"],
    "times_result": ["evidence", "Times", "prevails on", "restraint"],
    "post_result": ["evidence", "Post", "prevails on", "restraint"],
    "times_path": ["evidence", "Times", "has", "documented appellate path"],
    "post_path": ["evidence", "Post", "has", "documented appellate path"],
}
ALIASES = {"predicts_grave_danger": "government_forecast",
           "attributes_past_prejudice_claim": "past_harm_alleged",
           "post_challenges_harm_showing": "showing_challenged",
           "vacates_stays_entered": "stay_vacatur", "expects_public_damage": "white_forecast"}


def court(hits):
    claims = dict(COURT)
    records = []
    for hit in hits:
        role, pred, value = hit["role"], hit["predicate"], hit["value"]
        name = ALIASES.get(pred, pred.removeprefix("reports_"))
        if role == "white" and name == "burden_unmet":
            name = "white_burden"
        origin = {"role": role, "source": hit["source"],
                  "spans": [[hit["source"], hit["page"], *hit["span"]]]}
        if isinstance(value, str) and claims[name][0] != "time":
            if name == "stay_vacatur":
                clock = "stay_entry"
            else:
                clock = name + "_date"
                claims[clock] = ["time", *claims[name][1:]]
            records.append({**origin, "claim": clock, "value": value})
            value = True
        records.append({**origin, "claim": name, "positive": value is not False,
                        **({} if type(value) is bool else {"value": value})})
    issuers = {key: ["per_curiam"] for key in (
        "heavy_burden", "burden_unmet", "affirms_dc", "reverses_second", "remands_times",
        "stay_vacatur", "stay_entry")}
    issuers.update({"actual_harm": ["outcome"], "times_remand": ["second"],
                    "post_denial_affirmed": ["dc"], "decision_date": ["reporter"]})
    windows = {}
    for label, key in (("publication", "times_series_start_date"), ("suit", "sues_times_date"),
                       ("argument", "argument_date"), ("stay_entry", "stay_entry")):
        if key in claims:
            windows[label] = {"start": key, "end": "decision_date", "unit": "days"}
    return {
        "claims": claims, "records": records, "issuers": issuers, "windows": windows,
        "follow_up": {"harm_inquiry": {"requires": ["government_forecast", "times_series_start"],
                                       "outcome": "actual_harm"}},
        "templates": [CONTESTED],
        "rules": [
            ["failed_showing", "heavy_burden", "burden_unmet"],
            ["reversal", "failed_showing", "reverses_second"],
            ["times_result", "reversal", "remands_times"],
            ["post_result", "failed_showing", "affirms_dc"],
            ["times_path", "times_result", "times_remand"],
            ["post_path", "post_result", "post_denial_affirmed"],
            ["comparison_reopened", "part_one_declassification_year", "complete_report_available"],
        ],
    }
