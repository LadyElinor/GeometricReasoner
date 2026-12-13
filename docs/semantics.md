# A shared layer for evidence and decisions

A forecast can be documented even when its prediction remains unresolved. A decision can be issued without anyone verifying receipt. This layer gives each proposition a kind, an actor, a relation and a target. The reporting source is a separate field. The same graph engine handles both historical cases and a [small replacement request](../examples/semantic.json).

## Try it offline

From the checkout, run these commands with Python 3.11 or later.

```sh
python -m geometric_reasoner semantic examples/semantic.json
python -m geometric_reasoner semantic examples/semantic.json --omit-source delegation
python -m cases.semantics.packet challenger > /tmp/flight.json
python -m geometric_reasoner semantic /tmp/flight.json --omit-role narrative
python -m cases.semantics.packet papers > /tmp/legal.json
python -m geometric_reasoner semantic /tmp/legal.json --omit-source court
python -m unittest discover
```

In the replacement example 30 minutes are available for a task assumed to take 30 minutes. Receipt remains unknown. Withdrawing the delegation removes the evidence of authority needed to count the interval as usable. In Challenger, removing the narrative loses evidence of fax receipt while the signed recommendation survives. In the legal case the physical source `court` includes the reporter, per curiam and both concurrences. Removing just `--omit-role per_curiam` retains the other voices.

```python
import json
from pathlib import Path
from geometric_reasoner import semantic

packet = json.loads(Path("examples/semantic.json").read_text())
result = semantic(packet, omit_roles=["supervisor"])
print(result["findings"]["authorized_approval"])
print(result["windows"]["delivery"], result["follow_up"]["receipt"])
```

## What transfers

The [engine](../geometric_reasoner/semantic.py) uses the existing propagation model and verifies both the full closure and a second closure excluding disputed premises. It has no case names, source lists or historical answers. The [adapters](../cases/semantics/adapters.py) specify who spoke, what the events mean, which sources can establish a claim and which conjunctions matter. The [relation reader](../geometric_reasoner/relations.py) handles a small vocabulary of affirmative and negative clauses. Document-specific locators still supply the passage, actor and object.

Both adapters use this exact template. Each variable beginning with a dollar sign binds to a field. Repeated variables must match, regardless of claim IDs.

```json
[
  ["evidence", "$decision", "contested by", "$critic"],
  ["disposition", "$issuer", "issue", "$decision"],
  ["assertion", "$critic", "contest", "$decision"]
]
```

The same join connects Boisjoly to the written recommendation and the Times to the Second Circuit remand. Reassigning either objection to another decision makes its original link unknown. A statement of disagreement supplies no independent evidence that the critic was correct.

## Packet contract

Use one packet per case. Give separate events distinct targets or actor labels when wording alone would collide.

| Field | Meaning |
|---|---|
| `claims` | Map each unique ID to a four-field frame. The six kinds are assertion, evidence, authority, time, disposition and outcome. |
| `records` | Supply claim ID, source and reporting role. Optional `positive` defaults to true. Time observations need ISO dates or offset timestamps. Numeric readings use `value`. Optional spans give source, optional one-based page, then zero-based start and exclusive end in normalized text. |
| `issuers` | Restrict listed claims to explicit reporting roles. Rejected record indices appear in the result. Unlisted claims accept all roles. A role is supplied metadata and requires independent verification. |
| `rules` | Lists of conclusion ID and one or two prerequisite IDs. Positive support activates a rule. Only evidence can be derived. Authority, assertions, outcomes, dispositions and clocks need explicit observations. |
| `templates` | Same order as rules, using typed frames with shared variables. Only declared conclusions are emitted. |
| `bounds` | Lists of conclusion, estimate, uncertainty and boundary IDs. Require a unique value for each input in the same unit. Derive the comparison only if the upper estimate is strictly below the boundary. |
| `windows` | Named start and end time IDs with unit days or minutes. Optional prerequisites must be supported. A nonnegative integer duration uses an inclusive deadline. Missing, conflicting or reversed endpoints cannot establish feasibility. |
| `follow_up` | Named checks with prerequisite IDs and an outcome ID. A supported trigger opens the question. A supported positive or negative observation answers it. A negative answer may still leave work owed. |

Each finding includes its frame, answer, qualification, disputes and a witness path. Indices start at zero. A conditional result relies on disputed evidence in every derivation. Removing a source drops all records depending on it, including multi-span evidence. Repeated mentions are not counted as votes. A clean proof means the supplied graph has a path avoiding conflict. It cannot establish authenticity, source independence or the correctness of a policy.

## Evaluation

| Comparison | Scope | Matched |
|---|---|---:|
| Challenger | 22 answers and qualifications across six evidence sets | 132/132 |
| Pentagon Papers | 11 answers across the full packet and ten withdrawals | 121/121 |
| Edited passages | Seven engineering and six court edits | 13/13 |

These are regression checks against earlier exposed cases. The 253 historical comparisons reuse questions across withdrawals, including unknown answers. The 13 passage edits were designed during development. The [report](../reports/semantics.json) shows the changes, selected proofs and time windows. Neither the counts nor the example demonstrate accuracy on unseen documents.

- Challenger preserves the conditional justification and approximately 570 minutes to the morning review. Missing commitment time and intervention duration leave the halt question open. The packet cannot establish independent verification of corrective action.
- The Pentagon Papers run keeps the two rulings separate from actual damage. It withholds the publication interval when OCR dates conflict and recovers 17 calendar days after the same-page reread. The declassified sample and catalog enable further comparison. The harm inquiry remains open.
- The two previously failing substitutions, *concur* for *agree* and *accordingly* for *therefore*, preserve the legal results. Changing a remedy removes only the affected branch. Explicit denial of fax receipt yields negative support. Substituting another recipient leaves the original recipient unknown.

The offline exports use the previously recorded extraction results. To rerun the readers on original inputs, populate the [NASA cache](extraction.md) and the [legal corpus](pentagon.md) with the commands in those guides, then run

```sh
python -m cases.semantics.replay /tmp/rogers /tmp/papers --check
```

This rereads NASA scans, uses the legal corpus's normalized pages, reruns the disputed-page OCR retry and compares the generated report with the committed version. The earlier case readers and reports remain available for comparison.
