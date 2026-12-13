# United States v. Nixon | Discovery without a case adapter

**The structural transfer test failed.** A general English reader found many events and a few shared participants. It missed the condition governing the stay, failed to connect the motion to the denial and produced two false conflict alerts. The distinction matters because a reader can recognize a delivery deadline and still give a misleading account of when the duty applied.

[Discovery freeze](https://github.com/LadyElinor/GeometricReasoner/commit/1cbcc6f8466706eaa910c63722dea96d1941afd3) · [Reference freeze](https://github.com/LadyElinor/GeometricReasoner/commit/a2bd33c574069820f056ecf565c85fc8748f7b09) · [Scores](../reports/nixon.json) · [Evidence offsets and review flags](../reports/nixon-trace.jsonl)

## Experiment

I committed the reader before retrieving the case documents and the reference before running the reader on them. I knew the proposed case, chose the documents and labeled the targets myself. This is a same-author prospective test in a new case within law. Prior work already covered a different legal case. Pretraining exposure is unknown.

The reader receives normalized text, an opaque ID and an origin group. It imports neither historical adapter. English syntax, generic conditional markers and calendar parsing are built in. No domain entity list, domain predicates, decision roles or gold paths enter inference. The sources comprise four PDFs and two web texts. The [manifest](../discovery/nixon/sources.json) records their boundaries and hashes.

| Measurement | Result | What it measures |
|---|---:|---|
| Predicate located | 37/40 | A candidate verb begins at the marked offset |
| Required anchor fields recovered | 29/40 | Marked participant positions, polarity, modal and any specified date or dependency |
| Matched anchors with a supported signed finding | 21/40 | Eight other matches remained unresolved in the graph |
| Argument links | 4/9 | Both endpoints match and share a canonical participant |
| Full packet witness coverage | 6/9 | At least one labeled set of required mentions is present |
| Explicit conditional dependencies | 0/2 | Neither the stay nor the qualified invocation was linked to its prerequisite |
| Deadline constraints | 1/2 | The May 31 deadline was recognized. The May 24 cutoff was missed |
| Verified conflict alerts | 0/2 | Both alerts lost the proposition under discussion |

The 40 anchors sample passages. The 29 matches are **not** 29 verified facts. For example, the affirmation span contains the right object, but the alias resolver incorrectly maps *order* to *court*. A date on an edge need not be correctly scoped just because one expected date is present. There is no corpus-wide precision estimate.

## What was induced

The [reader](../discovery/induce.py) produced 6,557 event candidates and 1,915 predicate patterns. Of those, 610 recur in distinct sentence texts and 421 occur across documents. Patterns retain their event IDs. A one-off observation can support a candidate event without establishing a recurrent type. The reader reverses argument order for passive voice, preserves modal verbs, and proposes 223 aliases from name and apposition cues. All aliases have licensing offsets. A bad parse can still license a bad alias.

A signed graph uses the project's propagation and closure checker. Only unqualified assertions or satisfied explicit implications can activate. Missing evidence stays unknown. Opposed signs produce a dispute, and rederivation without disputed premises tests dependence. Support means the extractor found a path in text. It does not certify speaker attribution, authority or historical accuracy. A shared argument is weaker than an implication.

The engine matched the district court across accounts of denial and stay, and linked the President across the duty and appeal. It lost the second object in a coordinated filing, failed to unify variants of the subpoena and the tapes, and misread *appellate review* as an alias of the President. A page break placed a footnote inside the account of delivery and corrupted the recipient. The selected anchors did not catch every such error.

## Historical check and unresolved questions

The [May 20 district order](https://law.justia.com/cases/federal/district-courts/FSupp/377/1326/2343516/) set May 31 for delivery, subject to a stay if review was initiated before 4 p.m. on May 24. The [1974 opinion](https://www.govinfo.gov/content/pkg/USREPORTS-418/pdf/USREPORTS-418-683.pdf) at 689 and 713–716 records timely appeal and stayed enforcement, then affirms production for judicial inspection. It preserves review of particular material. The raw dates do not establish an uninterrupted opportunity for compliance or a right to withhold everything. No event supplied the complete interval and duration needed for the reader's time-fit test.

The [July argument](https://www.supremecourt.gov/pdfs/transcripts/1973/73-1766_73-1834_07-08-1974.pdf) supplies an advocate's account. When judicial records are removed the denial remains reported in that argument. The authority for the holding has been removed. The reader cannot independently reconstruct that distinction. The packet does not include separate original party briefs or the physical subpoena.

The [August 5 statement](https://www.presidency.ucsb.edu/documents/statement-announcing-availability-additional-transcripts-presidential-tape-recordings) adds a first-person report of turning over tapes of three conversations. [Grand jury testimony](https://www.archives.gov/research/investigations/watergate/nixon-grand-jury), June 23, 1975, part one, shares the speaker's provenance group. The later [Warner opinion](https://www.govinfo.gov/content/pkg/USREPORTS-435/pdf/USREPORTS-435-589.pdf#page=4) at 592–593 adds a judicial account and the clerk's description of copying selected material. The model detected both turnover mentions but missed their object link and the copying target. It could not establish complete delivery of every item, inspection of each recording or how long compliance required.

| Retained evidence | Anchor matches | Shared arguments | Covered / available witness sets |
|---|---:|---:|---:|
| Lower decision, argument, 1974 opinion | 22/29 | 3/7 | 5/7 |
| Add August statement | 26/33 | 3/7 | 6/8 |
| Add 1975 testimony | 27/35 | 3/7 | 6/8 |
| Add later court account | 29/40 | 4/9 | 6/9 |
| Remove 1974 opinion from full packet | 17/26 | 1/3 | 4/6 |
| Remove all three judicial accounts | 8/10 | No eligible pairs | 2/2 |
| Remove statement and testimony | 24/34 | 4/8 | 6/9 |

A witness set is available if its sources survive, and covered if all the required mentions match. This is a diagnostic for an evidentiary path. The evaluator supplies the query, so coverage cannot be called autonomous legal reasoning. Removing a document changes the denominator. In particular, 8/10 on the reduced packet says nothing about the missing decisions.

## Reopening and provenance

No genuine conflict about production was labeled in the packet. A later document introduced a false apparent conflict between two unrelated questions. Another false alert conflated statements about different cases in the same transcript. Source separation did not repair the missing complements. The [post-run audit](../discovery/audit.py) flags both for withholding because neither pair has complete core arguments. It was added after inspection and leaves the original score unchanged. A passing flag check gives no assurance that an event is true.

The runner validates source hashes, offsets, sentence digests, alias spans, condition references, type membership and proof witnesses on every rerun. These checks establish traceability only. Character offsets are zero-based, end-exclusive, measured in the normalized text. The graph retains every candidate's source. The compact trace retains offsets for the 37 located targets. Full graph generation is local.

Synthetic tests separately exercise conditional reopening, withdrawal, time fitting, passive voice, role binding and duplicate evidence. A separate-origin denial can change a supported premise to Conflict and a dependent conclusion to Conditional. Real-world conflict detection remains unvalidated. The next measurement should require intact clause complements, speaker identity, event scope and time before accepting a contradiction.

## Reproduce

From the checkout use Python 3.12, curl, Poppler pdftotext 25.03.0 and the optional English parser. The production graph solver has no new runtime dependency.

```sh
python -m pip install -r discovery/requirements.txt
python -m discovery.corpus discovery/nixon/sources.json /tmp/nixon > /tmp/packet.json
python -m discovery.induce /tmp/packet.json > /tmp/graph.json
python -m discovery.nixon.trace /tmp/packet.json /tmp/graph.json > /tmp/trace.jsonl
python -m discovery.nixon.evaluate /tmp/packet.json --check
python -m unittest discover
```

Different PDF text layers or HTML revisions can change offsets. The evaluator stops on a normalized source mismatch. Keep such a revision as a new corpus. The reference is exposed now.
