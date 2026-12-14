# Is the name on the group correct?

A reader can group every reference to the same person together and give the group somebody else's name. The [regression test](../tests/test_guarded.py) gives a perfectly grouped pair the wrong name and misses a third mention. Grouping F1 is 100%. Naming gives each person equal weight and reports 50% wrong and 50% missed.

Use [guarded review](../discovery/guarded.py) when showing a reviewer who might have acted. The [earlier reader](identity.md) remains available for reproducing the retrieval benchmark. Both provide suggestions. Neither authenticates an author, establishes receipt, changes the proof graph or merges people.

## Try it

From the repository root with Python 3.12, install the optional English parser for JSON packets. CSV indexing uses only the standard library.

```sh
python -m pip install -r discovery/requirements.txt
python -m discovery.guarded examples/guarded.json
python -m discovery.guarded examples/guarded.json --withdraw a
python -m discovery.guarded examples/identity.json --through 2024-05-02
python -m discovery.guarded examples/fields.csv --source-column record --column display
python -m unittest tests.test_guarded
```

In the [example](../examples/guarded.json), the bare Morgan remains unresolved. Director Morgan has a matching title on the full name in record a. Withdrawing a removes that support. The two similar display names in d remain separate. Offsets are zero-based, end-exclusive character positions in the original text.

## What licenses a proposal

The earlier reader ranks full names. The new check can withhold the winner, including a name inherited just because it was the only candidate. Scores and options remain visible. A proposal needs the original contextual threshold, margin and absence of a conflicting position, plus one of these supports.

- A matched position or explicit parenthesized given-name cue.
- Two other participant spellings and a content term with distinct occurrences. A word or neighbor shared by overlapping windows cannot by itself satisfy this check.
- In a document containing only one detected full name for that surname, a local Dr. or Prof. match, or a full name opening a short heading followed by the surname within the first 500 characters. A heading ends at the first line break within 100 characters and lacks terminal sentence punctuation. These are heuristics. A document may omit another person entirely.

The optional `python -m discovery.review ... --identity` overlay applies the same checks after ranking. A rejected name cannot reappear through the overlay's role or pronoun link. The legacy `--attribution` view remains available without these checks. Ranked event fields still reflect the original retrieval model.

## Preserve display fields

The [field reader](../discovery/displays.py) handles simple From, To, Cc, Bcc and Reply-To lines. It keeps the field label and display span, normalizes inverted names and initials for spelling comparison, and suggests one-character variants sharing a word of at least three characters. Variants may reflect OCR damage or genuinely different people. It never silently repairs the source or promotes a header to evidence of who spoke in the body. Wrapped headers, nested comments, malformed addresses and arbitrary OCR damage can still defeat this parser.

When a table already identifies the name column, index the field directly. The CSV command groups case-folded strings with whitespace normalized and retains every row separately. Row numbers count data records from one. Offsets refer to the decoded cell. Filter the rows before indexing. Retain original identifiers for verification. Even exact name matches can refer to different people.

## Two separate measurements

[Grouping and naming](../discovery/transfer/naming.py) operate on predictions after extraction. Use `grouping(gold, result)` for cross-document review pairs, including spelling-only comparisons. Its denominator includes people with at least two documents. Use `naming(gold, result["decisions"], accepted)` on independently labeled spans for the four outcomes correct, wrong, unresolved and missed. Each person's fraction contributes equally, including people in a single document. The accepted-name map is confined to scoring. If two people have the same accepted full name, this name-only measure refuses to distinguish them.

```python
from discovery.transfer.naming import naming

labels = {"b": [{"span": [0, 6], "person": "p1"}]}
accepted = {"p1": ["name:alice morgan"]}
decisions = {"b:0:6": {"key": "spelling:morgan"}}
assert naming(labels, decisions, accepted)["macro"]["unresolved"] == 1
```

## Historical regression check

The stricter reader trades coverage for restraint. On the two previously exposed diplomatic packets, equal-person grouping F1 fell. The evidence does not support a general improvement in retrieval. These reference IDs evaluate grouping. They do not supply a validated name for every mention.

| Packet | Frozen F1 | Guarded F1 | Correct pairs before → after | Wrong pairs before → after |
|---|---:|---:|---:|---:|
| China | 76.48% | 71.44% | 47,224 → 51,144 | 164 → 177 |
| Foreign economic policy | 75.71% | 62.99% | 10,400 → 10,280 | 0 → 0 |

Use the [pinned XML downloads](identity.md#exposed-cases-and-reproducibility) to replay the comparison. The command checks the frozen prediction hash first.

```sh
python -m discovery.transfer.guarded_eval china /tmp/identity/china.xml
python -m discovery.transfer.guarded_eval economy /tmp/identity/economy.xml
```
