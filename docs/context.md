# Which statements refer to the same thing?

The new [context reader](../discovery/context.py) connects the motion in a list of filings to the following claim and denial. It removes both previously reviewed false conflict alerts. Three of nine participant links remain open, including whether two turnover accounts concern the same material.

[Reproducible results](../reports/nixon-context.json) · [Prior conditional experiment](conditional.md) · [Original discovery experiment](nixon.md)

## Reading the results

This is development on an exposed case. The same six source hashes, 40 targets and nine link queries were used throughout. The grammar rules were written after inspecting the errors. The model receives only document ID, origin and normalized text. It has no case vocabulary. An unseen-domain result would require a new packet.

| Full Nixon packet | Previous conditional reader | Context reader, original scorer | Context reader, multiple mentions |
|---|---:|---:|---:|
| All fields at a labeled event | 32/40 | 32/40 | 36/40 |
| Shared participants at matched endpoints | 4/9 | 4/9 | 6/9 |
| Questions with a complete set of mentions | 8/9 | 8/9 | 9/9 |

The original scorer checks one actor and one object. The [extended scorer](../discovery/nixon/context_eval.py) keeps every original date, modality, dependency, polarity and adjunct requirement. For an absent role it also accepts a unique additional mention at the labeled character position in that role. Matching two endpoints requires a shared participant group. The expanded scores describe candidate coverage. They give no estimate of corpus-wide precision.

Four additional object spans account for the change.

- The district record and the 1974 opinion each name a motion as a second item. A later demonstrative in the opinion points back to the singular motion. The subsequent denial retains the shared purpose and is distinguished from the plural alternatives. The report gives the entire chain of offsets under `link_endpoints`.
- A noun after a participle in the later copying account becomes a candidate object. This is a tentative parse. The copying query depends on it.
- A partitive in the later admission account names a collection. The statement applies to a subset. Finding the noun says nothing about admission of the whole collection.

The three missing links involve the requester in oral argument, a long and short description of the subpoena, and the scope of the recordings in the two turnover accounts. No historical permission or compliance opportunity became active. All six guarded modal paths remain unresolved.

| Retained evidence | Matched fields | Participant links | Complete / available mention sets |
|---|---:|---:|---:|
| Lower decision, argument, 1974 opinion | 27/29 | 5/7 | 7/7 |
| Add August statement | 31/33 | 5/7 | 8/8 |
| Add testimony | 32/35 | 5/7 | 8/8 |
| Full | 36/40 | 6/9 | 9/9 |
| Remove 1974 opinion | 22/26 | 1/3 | 6/6 |
| Remove judicial accounts | 8/10 | None eligible | 2/2 |
| Remove presidential sources | 31/34 | 6/8 | 9/9 |

Removing the 1974 opinion takes both new motion links out of the eligible set. Each run rebuilds bindings and statements from retained sources. A surviving account cannot supply the authority of a withdrawn source by itself.

## Two levels of identity

**Participant candidates** share a name, number, purpose and purpose object where available. Every mention carries its source, sentence, role, character offsets and extraction method. A demonstrative can reference a unique compatible mention in the previous sentence. A definite phrase with an omitted purpose object can inherit one distinct target within 512 preceding characters. Both are English heuristics. Shared wording can still conflate separate things. These links do not authorize substituting events or merging all members of a collection.

**Signed propositions** use stricter identity for the checked graph solver. Actor, predicate, object, tense, modal, modifiers, dates and subordinate clauses contribute to identity. An outer denial changes the sign. Negation inside a reported clause changes its content. The reader retains offsets and hashes of normalized token sequences. This preserves distinctions such as a panel declining to confirm a failure and a panel confirming the absence of failure. A reported clause alone cannot establish the underlying event. The reader also withholds a coordinated verb that depends on a shared subject. In a phrase such as “will not approve or sign,” the second verb stays attached to the complete clause. This conservative choice can miss valid actions in affirmative lists.

The reader can align active and passive wording when both roles are present. A surname or explicit role can resolve to a unique full personal name. Competing names lead to abstention. Naming evidence is included in the origin check for conflicting witnesses. Unresolved pronouns and missing actors restrict matching. Undated modal prerequisites use direct assertions matching the proposition. Dated guards retain the earlier cutoff logic.

The reader gave 6,557 events 6,548 proposition IDs. Only two IDs crossed documents. Both pairs contain embedded language repeated in the argument and opinion. Both remain Unknown. The first run also grouped two instances of a coordinated verb detached from its governing modal. Keeping the shared clause removed that match. This sparse result suggests the reader may split equivalent statements. The 611 recurring participant groups provide a weaker kind of link.

Both prior alerts paired different complement spans. Their fingerprints now differ and the full run emits zero conflicts. That outcome alone cannot measure recall. [Authored controls](../tests/test_context.py) retain a genuine opposite-sign pair across voices and reopen a guarded permission on a separate-origin denial of the same report. Withdrawal restores its prior status. Origin labels alone cannot certify independence.

## Run and inspect

Prepare the parser and normalized text using the [baseline instructions](nixon.md#reproduce).

```sh
python -m discovery.context /tmp/packet.json > /tmp/context.json
python -m discovery.nixon.context_eval /tmp/packet.json --check
python -m unittest tests.test_context -v
```

Use the proposition ID for signed findings. Older readers key findings by a shorter event description. Replaying the graph rebuilds it from the input and checks equality, including offsets, links and witnesses.

```python
import json
from collections import defaultdict
from pathlib import Path

from discovery.context import replay

records = json.loads(Path("/tmp/packet.json").read_text())
graph = json.loads(Path("/tmp/context.json").read_text())
replay(graph, records)
sources = defaultdict(set)
for event in graph["events"]:
    sources[event["proposition"]["id"]].add(event["source"])
    finding = graph["findings"][event["proposition"]["id"]]
    if finding["status"] == "Conflict":
        print(event["id"], finding["paths"])
print(sum(len(s) > 1 for s in sources.values()), "cross-document proposition IDs")
```

Remaining weaknesses include implicit speakers, role changes over time, cross-document paraphrase, ambiguous attachment and distinguishing an entire set from overlapping subsets. A useful next evaluation would include hard negative pairs sharing every noun and date while changing only the speaker, scope or affected subset.
