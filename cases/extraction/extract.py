"""Case-specific patterns over normalized source text, without graph access."""
import argparse
import json
import re
from datetime import datetime

from .read import DIGESTS, digest, read, url


def time_of(day, clock, period):
    # Packet metadata supplies the evening/morning dates and Eastern zone.
    value = datetime.strptime(f"1986-01-{day} {clock} {period} -0500", "%Y-%m-%d %I:%M %p %z")
    return value.isoformat(timespec="minutes")


def extract(texts, interpret=True):
    hits = []

    def match(name, regex):
        m = re.search(regex, texts.get(name, ""), re.I)
        if m:
            return name, m
        return None

    def emit(record, key, *spans, value=True, interpretation=False):
        if not all(spans) or (interpretation and not interpret):
            return
        hits.append({"record": record, "key": key, "value": value, "interpretation": interpretation,
                         "spans": [[file, *m.span()] for file, m in spans]})

    # A minimum recommendation is an objection to proceeding below the minimum.
    chart = match("v5p940.jpg", r"O-RING TEMP\w* MUST BE [≥=> ]*(\d{2})\s*°F AT LA+UN[CE]H\b")
    if chart:
        emit("chart", "boundary_F", chart, value=int(chart[1][1]))
        emit("chart", "initial_hold", chart)
        emit("chart", "-basis_sufficient", chart, interpretation=True)

    # Do not treat the mere presence of handwriting as receipt of the final go.
    author = match("v5p942.jpg", r"Marshall Space Flight Center.{0,150}FROM:.{0,40}Lovingood"
                   r".{0,110}Low Temperature Effect on SRM O-Ring")
    hearing = match("v5p943.jpg", r"notes I wrote as Joe Kilminster presented the final "
                    r"M[IT]{2} recommendation after the MTI caucus")
    direction = match("v5p943.jpg", r"signed recommendation by MTI to proceed with the launch")
    emit("notes", "marshall_aware", author, hearing)
    emit("notes", "oral_go_heard", author, hearing, direction, interpretation=True)

    signed = match("v5p941.jpg", r"MTI recommends STS-\w+ launch proceed on \d+ January \d{4}")
    emit("signed", "written_go_issued", signed)
    emit("signed", "basis_sufficient", signed, interpretation=True)
    emit("signed", "prediction_inconclusive", match(
        "v5p941.jpg", r"temperature data not conclusive (?:on|in) predicting primary O-ring"))

    chapter = "v1ch5.htm"
    hold = match(chapter, r"initial written recommendation of the contractor advising against "
                 r"(?:the )?launch at temperatures below \d+ degrees Fahrenheit")
    emit("narrative", "initial_hold", hold)
    emit("narrative", "-basis_sufficient", hold, interpretation=True)
    emit("narrative", "continuing_dissent", match(
        chapter, r"continuing opposition of the engineers at Thiokol after the management reversed"))
    emit("narrative", "marshall_aware", match(
        chapter, r"called Dr\. Judson Lovingood,.{0,80}at Marshall Space Flight Center, "
                 r"to inform him of the concerns about the O-rings"))
    fax = match(chapter, r"Kilminster faxes Thiokol.s recommendation to launch.{0,90}"
                r"Fax is signed by Kilminster")
    emit("narrative", "written_go_issued", fax)
    receipt = match(chapter, r"McDonald retrieves (?:the )?fax at KSC")
    if fax and receipt and 0 <= receipt[1].start() - fax[1].end() <= 20:
        emit("narrative", "written_go_received_ksc", fax, receipt)
    meeting = match(chapter, r"Approximately (\d+:\d\d) (AM|PM) \(EST\) NASA Levels I and (?:Level )?II "
                    r".{0,100}Mission Management Team Meeting\s*\. Ice conditions")
    if meeting:
        emit("narrative", "review_meeting", meeting)
        emit("narrative", "meeting", meeting, value=time_of(28, *meeting[1].groups()))

    testimony = "v5part2.htm"
    chair = match(testimony, r"I am the chairman of the Mission Management Team meeting\. "
                  r"However, when Mr\. Moore is in attendance,.{0,105}I yield to him for the final decision")
    briefing = match(testimony, r"I reviewed the context of this meeting with Mr\. Jesse Moore")
    emit("aldrich", "chair_to_final_authority", chair, briefing)
    call = match(testimony, r"came at (\d+:\d\d) that evening at the motel\. There was a call "
                 r"from (?:Larry )?Mulloy and (?:Stan )?Reinartz")
    denial = match(testimony, r"concerns expressed by Thiokol.{0,220}recommended against launch"
                   r".{0,270}MR\. ALDRICH\s*:\s*None of that was discussed")
    if call and chair and 0 <= call[1].start() - chair[1].end() < 1200:
        emit("aldrich", "chair_contact", chair, call)
        emit("aldrich", "call", call, value=time_of(27, call[1][1], "PM"))
        if denial and 0 <= denial[1].start() - call[1].end() < 1500:
            emit("aldrich", "-dispute_relayed_on_call", call, denial)

    emit("operations", "launch_poll_go", match(
        "v1ch2.htm", r"hold at launch minus nine minutes,.{0,40}crew and all members of the "
        r'launch team gave their "?go"? for launch'))
    launch = match("v1ch2.htm", r"final flight of the Challenger began at (\d+:\d+:\d+\.\d+) "
                   r"([ap])\.m\., Eastern Standard Time, (January \d+, \d{4})")
    if launch:
        clock, period, date = launch[1].groups()
        stamp = datetime.strptime(f"{date} {clock} {period}m -0500", "%B %d, %Y %I:%M:%S.%f %p %z")
        emit("operations", "launched", launch)
        emit("operations", "liftoff", launch, value=stamp.isoformat(timespec="milliseconds"))

    estimate = match("v1ch4.htm", r"right aft field joint circumference was estimated to be "
                     r"(-?\d+)\s*degrees (?:\+/-|±) (\d+) degrees Fahrenheit")
    if estimate:
        for key, number in zip(("estimate_F", "plus_minus_F"), estimate[1].groups(), strict=True):
            emit("thermal", key, estimate, value=int(number))

    for page in ("v4p684a.jpg", "v4p684b.jpg"):
        delay = match(page, r"engineering recommendation was to delay the flight until the seal "
                      r"[vw]as at \d+°F")
        emit("boisjoly", "initial_hold", delay)
        objection = match(page, r"I personally do not agree with some of the statements made in "
                          r"Joe [KR]ilminster.s written summary stating that .{0,50}okay to fly")
        emit("boisjoly", "personal_written_objection", objection)
        emit("boisjoly", "continuing_dissent", objection)
        emit("boisjoly", "-basis_sufficient", objection, delay, interpretation=True)
    return hits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache")
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    texts = read(args.cache, args.fetch)
    sources = {k: {"url": url(k), "sha256": DIGESTS[k], "text_sha256": digest(v.encode())}
               for k, v in texts.items()}
    print(json.dumps({"sources": sources, "hits": extract(texts)}, indent=2))
