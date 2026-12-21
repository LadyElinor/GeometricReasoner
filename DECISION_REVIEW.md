# Reconstructing consequential decisions

## Typed evidence graphs

A reviewer warns a launch chair. A later hearing repeats the same witness’s account.

Encode the hearing as a report about the original claim. Keep distinct edges for advice, receipt, consideration and causal influence. Test whether deleting the shared origin changes the query answer.

**Supported in this example** — reviewer → advised → chair.

**Open question** — warning → caused → delay?

Trace whether the chair received and considered the warning before deciding. Seek a decision record that attributes the delay to it.

## Review standard · edition 1

Start with the person exposed to loss. Record the last time someone could still change the outcome. Reconstruct both the choice and the fate of the evidence about it. Include a decision to withhold a proposal from review.

1. **Authority.** Name the office, scope, delegation, expiry and available appeal. Identify who controlled the agenda, who recommended, who decided and who could reverse the decision. Record informal influence as a separate claim.
2. **Information.** Freeze the evidence available to each actor at the time. Record the options, including delay, the strongest dissent, uncertainties and comparable risks to affected people. Distinguish knowledge at the time from facts learned later.
3. **Execution.** Trace preparation, advice, authorization, order, dispatch, receipt, implementation and observed effect separately. Identify the source for each transition. Distinguish what a witness heard directly from what they inferred.
4. **Oversight.** Trace the challenge, reviewer independence, access, response, deadline, available remedy and verified repair. Identify who inherits the duty if the office changes hands. An uncertain attribution need not delay protection.
5. **Records.** Follow drafts, edits, custody, retention, release and correction. Preserve the original alongside the revision. Record search scope, access restrictions and production dates. An inventory proves a listing. A request proves a request. Neither establishes the contents or final production.

## One row per claim

| Field | What to enter |
|---|---|
| Identity | Case, version, claim ID, actor, precise action, object and affected party |
| Time | Event interval, recording date, receipt time, decision deadline and review cutoff. Mark unknowns explicitly |
| Basis | Source ID, stable location and page or span, creator, custodian, original information source and any shared dependencies |
| Interpretation | Direct observation, reported statement or inference. State the narrow proposition the record supports and any counterevidence |
| Judgment | Status, reasons, strongest alternative, consequence if wrong and the specific evidence that could change the finding |
| Follow-through | Reviewer, next action, due date, outstanding loss, remedy evidence and revision history |

Use **documented** for a record of the stated act, **corroborated** for independently supported findings, **disputed** for material conflict, **alleged** for an attributed unverified claim, **unresolved** for insufficient evidence and **contradicted** for a claim undermined by affirmative evidence. Record confidence and source access separately. A sworn statement documents testimony. Test the underlying event independently.

## Before closing or publishing

- Remove one shared source at a time. A question quoting a witness and a later account from that witness still depend on one origin.
- Compare clocks. A message available only after a decision cannot explain it through that delivery. Earlier access establishes opportunity. Demonstrating influence requires evidence of use. Overlapping or unknown times leave order unresolved.
- Compare alternatives under the same standard. Preserve the strongest reasonable defense. Keep counterfactual outcomes conditional.
- Publish a safe, redacted explanation with source locators and outstanding gaps. Keep sensitive identities and restricted records out of public examples. Log the prior conclusion, new evidence, reason for revision and remaining duties.

## Reproducible exercise

Run `python3 decision_review.py --test` and `python3 decision_review.py --example` from the project root. The example is synthetic. Copy its JSON to a working file, edit it and run `python3 decision_review.py path/to/file.json`. Use one case per file. Times are inclusive integer intervals on one clock or null. A source origin identifies the underlying witness or observation, even across publications.

The checker groups exact propositions, counts declared origins, preserves conflicting reports and tests whether receipt could precede a decision. Its labels describe supplied reports. Human reviewers must verify authenticity, actual independence, causation, authority and remedy. The project command `python3 -m geometric_reasoner review-evidence packet.json` reads the same packet. Review mode performs no domain action and grants no permission. The timing result applies to one delivery and decision per packet. Duplicate JSON fields are rejected.

[Lean model](formal/Local.lean) — Repeating a known claim and origin leaves support unchanged. Withdrawal leaves support exactly when some other origin supports that claim. Distinct labels do not certify independence. These theorems concern the model. They do not verify the Python parser.


## Historical calibration

In the [Senate hearing of February 7, 2013](https://www.govinfo.gov/content/pkg/CHRG-113shrg80718/html/CHRG-113shrg80718.htm), compare Senator Chambliss’s question about a cable with Brennan’s answer about advice. The answer supports opposition and consultation. It leaves transmission of the alleged cable unverified. Compare [Commission chapter 4](https://www.9-11commission.gov/report/911Report_Ch4.htm) with [notes 29–34](https://www.9-11commission.gov/report/911Report_Notes.htm). A dated field order cannot supply the date of a separate recommendation. These distinctions inform the exercise without deciding historical responsibility.

## Dated ancestry-aware review (opt-in)

Use `python -m geometric_reasoner review-evidence examples/decision-ancestry.json`.
This derived example retains the exact evidence/control declarations in
`examples/ancestry.json`: two declared reports have one shared evidence
root, and one control chain remains incomplete. The new review includes
dated report eligibility, separate ancestry diagnostics, typed propagated
source withdrawals, and unresolved-survivor flags. Neither root disjointness
nor common control establishes actual independence or causal influence.

See [Relay Atlas intake contract](docs/relay-atlas-intake.md) for the sidecar
format, output semantics, time boundaries, and limits. Packets without
`ancestry` retain the original result; direct-label `without` remains available
as a comparison, not as the propagated test. The separate
[Lean specification](formal/DecisionAncestry.lean) models dated reachability,
withdrawal, retained conflict and non-promotion; it does not prove the Python
implementation or the truth of supplied declarations.
