# GeometricReasoner

A small graph model for controlled English deductions, typed evidence and 2D motion. It follows the links from the subject to a claim, checks every deduction and reports which premises matter. The default answers are **True**, **False**, **Unknown** and **Conflict**. Each logical finding shows whether the answer depends on a disputed premise and gives an independent proof when one exists.

On **128 new pairs of controlled questions**, this model got both answers right on **128 pairs**. Sophontic Phase 4b got 44 and a text shortcut got 32. Across all 64 pairs that changed the starting class or rewired two rules, Phase 4b kept the same answer on both sides. This model followed the changed path each time.

[See the comparison and its limits](docs/results.md) · [Input formats and evidence](docs/guide.md) · [Formal checks in Lean](formal/Local.lean)

[Shared semantic layer](docs/semantics.md) tracks who said or did what, which authority applied, what time was available and which outcomes remain open. It includes a runnable packet and a comparison across both historical cases.

[Typed relational coherence](docs/realizability.md) adds an explicit finite joint-feasibility checker separate from evidence closure and identity extraction.

[Challenger launch decision](docs/challenger.md) runs a hand-coded historical case with source withdrawals, timed escalation and a reopened finding. [Extract the evidence from NASA records](docs/extraction.md) and compare it with both versions of the hand-coded case.

[Pentagon Papers transfer experiment](docs/pentagon.md) compares 40 frozen targets with the unchanged reader and an adapted legal reader. It includes extraction failures, source withdrawals and wording controls.

[Adapter-free discovery on United States v. Nixon](docs/nixon.md) tests a frozen general English reader against six sources. It recovered four of nine participant links and missed the condition governing the stay. The optional reader requires a separate parser installation.

[Conditional reasoning follow-up](docs/conditional.md) recovered both labeled dependencies after the errors were known. It still leaves the historical compliance window open. The report separates text matches, rule applicability and time remaining.

[Contextual identity and proposition preservation](docs/context.md) follows separately named items across sentences and keeps the content of reported statements in the graph. The Nixon report shows the original scores alongside an expanded measure for multiple participants.

[Paraphrase review experiment](docs/similarity.md) tests whether a protected linear adjustment can improve retrieval. Both edits failed validation. The optional reader returns source-linked suggestions, and the proof graph stays unchanged.

[Contextual passage review](docs/review.md) compares four ways to rank related passages from the three historical packets. Prioritizing explicit actors and objects helped more than adding context alone. Source withdrawal rebuilds the rankings.

[Participant resolution and attribution](docs/attribution.md) tests name links and signatures against two State Department volumes and quotation speakers against independent annotations. The optional review command preserves ambiguous spellings and reported claims as candidates.

[Identity review with equal weight per person](docs/identity.md) compares date, position, neighboring names and document context across four historical volumes. The two fresh volumes show that detecting repeated names accounts for most of the gain.

[Guarded identity review](docs/guarded.md) checks the proposed name separately from grouping accuracy. It preserves unresolved surnames, email display fields and possible OCR variants. Stricter checks reduced grouping coverage on historical records.

## Run it

Use Python 3.11 or newer from this checkout. The reasoner and its tests need only the standard library.

```sh
python -m geometric_reasoner ask --investigate \
  "Every fern is green. Every rose is not green. Fay is a rose. True or false: Fay is green."
python -m geometric_reasoner locate examples/motion.json
python -m geometric_reasoner semantic examples/semantic.json
python -m geometric_reasoner batch < examples/requests.jsonl
python -m unittest discover
```

The first answer is **False**. Removing either the rose rule or Fay's membership changes the result to **Unknown**. Removing the fern rule changes nothing. Changing just the word *rose* in Fay's membership to *fern* makes the answer **True**.

The motion example travels 100 metres east in two minutes at 3 km/h, then 4 metres north. A second route checks the displacement. The result is **NE** with a squared distance of 10,016 m².

```python
from geometric_reasoner import solve, locate

result = solve("Ira is a pilot. Every pilot is calm. True or false: Ira is calm.",
               investigate=True)
print(result["answer"], result["steps"], result["changes_on_removal"])

result = locate({"from": "pier", "to": "boat", "edges": [
    {"from": "boat", "to": "pier", "delta": ["-1/3", 2], "unit": "m"}
]})
print(result["answer"], result["delta_m"])  # SE ['1/3', '-2']
```

For an installed command, run `python -m pip install .` and then `geometric-reasoner ask "True or false: Ira is calm."`. That request has no evidence and returns **Unknown**. Each request starts with an empty graph.

## What is learned

The [trainer](geometric_reasoner/train.py) fits 11 integer coefficients using six binary input patterns and 81 synthetic coordinate examples. A recurrent threshold unit activates a rule when all its premises have arrived. A linear map updates a position from a displacement. The [checkpoint](geometric_reasoner/checkpoint.json) must pass all allowed gate counts and the four coordinate basis tests when loaded.

The grammar, graph construction, evidence checks, policy choices and unit conversions are handwritten. The training targets encode known logical and arithmetic operations. Equivalent explicit operations give the same predictions, so accuracy here measures the entire system. This project trains its own small model from scratch. It does not fine-tune the Sophontic language model.

```sh
python -m geometric_reasoner.train /tmp/fit.json
python -m geometric_reasoner --checkpoint /tmp/fit.json locate examples/motion.json
```

## Evaluation

| Task | GeometricReasoner | Sophontic Phase 4b |
| --- | ---: | ---: |
| Fresh logic, both answers correct | 128/128 | 44/128 live |
| Known regression pairs | 272/272 | 142/272 recorded |
| Original MiniBench with benchmark rules | 3,000/3,000 | 3,000/3,000 published |
| Separate geometry and motion cases | 128/128 | No comparison |

The default policy reports contradictory evidence on all 500 original D2 pairs, giving **2,500/3,000** on the archive. Explicitly selecting `--policy minibench` gives priority to the two-class rule. The fresh comparison and regression tests use the default policy.

These are synthetic problems in a narrow, known grammar. The results measure a specialized solver. They give no estimate of open-ended language ability.

The [evaluation plan](docs/protocol.md) and [frozen implementation](https://github.com/LadyElinor/GeometricReasoner/commit/1097cca9a09a620106576762cba1a210e64300f6) precede the first use of the committed seed. Reproduce the scores with the saved baseline or inspect a single pair, including both explanations.

```sh
python -m verification.replay
python -m verification.replay --show membership --index 0
python -m verification.replay --show conflict --index 3
```

[Reproduction instructions](docs/results.md#reproduce-the-run) include live Phase 4b inference, the external curriculum, the original scorer and a separate QSD check of the labels.

See [dated evidence and control ancestry](docs/ancestry.md) for a review-only comparison of declared roots and unresolved ancestry.

## Reconstructing consequential decisions

[Review standard and worked example](DECISION_REVIEW.md) · [Evidence check](decision_review.py)

Run `python3 -m geometric_reasoner review-evidence packet.json` to inspect a case without executing it. Generate a sample with `python3 decision_review.py --example > packet.json`. See the guide for limits.

[Lean model](formal/Local.lean) — Repeating a known claim and origin leaves support unchanged. Withdrawal leaves support exactly when some other origin supports that claim. Distinct labels do not certify independence. These theorems concern the model. They do not verify the Python parser.


Encode the hearing as a report about the original claim. Keep distinct edges for advice, receipt, consideration and causal influence. Test whether deleting the shared origin changes the query answer.
