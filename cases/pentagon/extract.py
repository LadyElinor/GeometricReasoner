"""Targeted span rules. No reference file or scorer imports."""
import json
import re
import sys
from datetime import date
from pathlib import Path

from .corpus import clean, scan, sha

# Speaker/source boundaries, one-based PDF pages. "court" is a single physical file.
SCOPE = {"reporter": ("court", 1), "per_curiam": ("court", 2),
         "stewart": ("court", 18), "white": ("court", 19)}
DATE = r"June (?P<day>\d{1,2}),? (?P<year>\d{4})"
DAY = r"June (?P<day>\d{1,2})\b"
START = r"Times case\. On June (\d+), (\d+), and (\d+) the Times published"


def read_series(text):
    m = re.search(START, text, re.I)
    if m:
        return [int(x) for x in m.groups()]
    return []


def observations(pages):
    hits = []

    def find(role, page, predicate, pattern, kind="fact"):
        name, n = SCOPE.get(role, (role, page))
        if name not in pages or n > len(pages[name]):
            return
        text = pages[name][n - 1]
        if role == "per_curiam":
            text = text.split("So ordered.")[0]
        match = re.search(pattern, text, re.I)
        if match is None:
            return
        value = True
        if kind == "date":
            # Undated month/day references inside the June litigation use the case year.
            groups = match.groupdict()
            value = date(int(groups.get("year", 1971)), 6, int(groups["day"])).isoformat()
        elif kind == "count":
            value = int(match[1]) if match[1].isdigit() else {"twenty-seven": 27}[match[1].lower()]
        hits.append({"role": role, "predicate": predicate, "value": value,
                     "source": name, "page": n, "span": list(match.span())})

    find("usbrief", 2, "seeks_both_restraints",
         r"United States to enjoin the New York Times and the Washington Post from publishing")
    find("usbrief", 3, "narrows_request", r"now seeks to bar only the publication of a relatively small number")
    find("usbrief", 3, "predicts_grave_danger", r"disclosure would pose a .?grave and immediate danger")
    find("usbrief", 3, "reports_times_series_start",
         START.replace(r"(\d+)", r"(?P<day>\d+)", 1), "date")
    find("usbrief", 3, "sues_times", DATE + r", the United States instituted the present suit", "date")
    find("usbrief", 3, "seeks_times_tro", r"government sought a temporary restraining order")
    find("usbrief", 4, "reports_times_tro",
         DATE + r", after a hearing,.{0,55}entered a temporary restraining order", "date")
    find("usbrief", 4, "reports_times_pi_denied",
         DATE + r", the district court denied .{0,50}preliminary injunction", "date")
    find("nytbrief", 3, "challenges_remand", r"Court of Appeals improperly remanded the action")
    find("nytbrief", 14, "times_series_start", DATE + r", the New York Times commenced publication", "date")
    find("nytbrief", 14, "sues_times",
         DATE + r", the United States instituted .{0,110}order enjoining", "date")
    find("nytbrief", 15, "reports_times_tro",
         DATE + r", over the opposition of the Times, entered a temporary restraining order", "date")
    find("nytbrief", 15, "attributes_past_prejudice_claim",
         r"General Counsel of the Defense Department stated .{0,105}has prejudiced the defense interests")
    find("wpbrief", 7, "post_series_start", DAY + r" and \d+, the Post published", "date")
    find("wpbrief", 7, "seeks_post_tro",
         r"suit against the Post commenced .{0,30}" + DAY + r" with an application .{0,85}temporary restraining order", "date")
    find("wpbrief", 7, "reports_post_tro_denied", r"District Court, noting .{0,90}denied the temporary restraining order")
    find("wpbrief", 30, "asks_affirmance", r"judgment of the Court of Appeals for the Distri[ce]t of Columbia should be affirmed")
    find("amicibrief", 1, "congressional_amici", r"brief of (twenty-seven|\d+) members of congress", "count")
    find("amicibrief", 4, "opposes_advance_censorship", r"prior restraint forbids advance censorship")
    find("argument", 1, "argument_date", "Date " + DATE, "date")
    find("argument", 57, "post_challenges_harm_showing", r"Government has not yet brought .{0,160}conjecture and surmise")
    find("second", 1, "times_remand",
         "Decided " + DATE + r".{0,420}PER CURIAM:.{0,90}case be remanded", "date")
    find("second", 1, "limited_stay_continues", r"vacated except as to those items.{0,100}continue in effect")
    find("dc", 1, "post_denial_affirmed",
         "Decided " + DATE + r".{0,1100}PER CURIAM:.{0,110}denying a preliminary injunction.{0,165}We affirm the district court", "date")
    find("reporter", 1, "argument_date", "Argued " + DATE, "date")
    find("reporter", 1, "decision_date", "Decided " + DATE, "date")
    find("per_curiam", 2, "seeks_both_restraints", r"States seeks to enjoin the New York Times and the Washington Post")
    find("per_curiam", 2, "heavy_burden", r'Government .?thus carries a heavy burden')
    find("per_curiam", 2, "burden_unmet", r"Government had not met that burden\. We agree")
    find("per_curiam", 2, "affirms_dc", r"District of Columbia Circuit is therefore affirmed")
    find("per_curiam", 2, "reverses_second", r"Second Circuit is reversed")
    find("per_curiam", 2, "remands_times", r"case is remanded with directions.{0,105}Southern District of New York")
    find("per_curiam", 2, "vacates_stays_entered", "stays entered " + DATE + r", by the Court are vacated", "date")
    find("stewart", 18, "declines_to_find_certain_damage", r"cannot say that disclosure.{0,80}irreparable damage")
    find("white", 19, "expects_public_damage", r"substantial damage to public interests.{0,50}confident that their disclosure will have that result")
    find("white", 19, "burden_unmet", r"United States has not satisfied the very heavy burden")
    find("study", 1, "part_one_declassification_year", r"Declassified per Executive Order.{0,90}Date: (\d{4})", "count")
    find("release", 1, "times_series_start", r"New York Times published the first unauthorized release.{0,65}" + DATE, "date")
    find("release", 1, "announces_release_for", DATE + r", the National Archives.{0,95}will release", "date")
    find("nara", 1, "complete_report_available", r"complete Report is now available with no redactions")
    return hits


def retry_series(pages, folder):
    """Flag a descending day list and reread the same scan. Preserve both outputs."""
    days = read_series(pages["usbrief"][2])
    if days == sorted(days):
        return pages, {}
    text = clean(scan(folder / "usbrief.pdf", 3, 300))
    retry = read_series(text)
    accepted = len(retry) == 3 and 1 <= retry[0] < retry[1] < retry[2] <= 30
    revised = pages.copy()
    if accepted:
        revised["usbrief"] = list(pages["usbrief"])
        revised["usbrief"][2] = text
    return revised, {"first": days, "retry": retry, "accepted": accepted,
                     "source": "usbrief", "page": 3, "dpi": 300, "sha256": sha(text.encode())}


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    pages = json.loads((folder / "pages.json").read_text())
    revised, audit = retry_series(pages, folder)
    print(json.dumps({"initial": observations(pages), "retry": audit,
                      "revised": observations(revised)}, indent=2))
