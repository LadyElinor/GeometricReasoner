# When does a rule apply?

The [frozen Nixon reader](nixon.md) found a duty to deliver material and missed the condition that could interrupt it. The [second reader](../discovery/conditional.py) links both labeled conditions to their consequences. It still cannot establish from the text alone that the historical trigger was satisfied or how much time remained for compliance.

This is a **development result after seeing the errors**. Both readers use the same English parser, six normalized documents, 40 targets and seven source sets. The new reader adds English grammar rules, including inverted *should* and a repair for a subject attached to a modal before a parenthetical. It receives opaque document IDs, origin groups and text. It has no legal vocabulary, authority hierarchy or access to the test labels. A fresh domain is needed to measure generalization.

## What changed

| Full packet | Frozen | Revised |
|---|---:|---:|
| Located predicate | 37/40 | 38/40 |
| All specified anchor fields | 29/40 | 32/40 |
| Explicit condition dependencies | 0/2 | 2/2 |
| Labeled deadline dates | 1/2 | 2/2 |
| Shared participant links | 4/9 | 4/9 |
| Queries with a complete set of mentions | 6/9 | 8/9 |

[Original report](../reports/nixon.json) · [Revised report and evidence offsets](../reports/nixon-conditional.json) · [Scorer](../discovery/nixon/conditional_eval.py)

Only three targets changed. The first two belong to the [district order](https://law.justia.com/cases/federal/district-courts/FSupp/377/1326/2343516/). Initiating review had a strict local cutoff before 4 p.m. on May 24, 1974. A stay depended on that initiation and extended pending completion of review. The original delivery deadline included May 31. The third target is the qualified permission to invoke privilege in the [opinion, p. 713](https://www.govinfo.gov/content/pkg/USREPORTS-418/pdf/USREPORTS-418-683.pdf#page=31). The new reader keeps the clause describing the President's assessment with the prerequisite. The frozen labels score deadline dates and links. The clock, comparison strictness and ending phrase are additional observations.

The same opinion reports a timely appeal on p. 689. The reader has no verified equivalence between filing that notice and initiating the required review. Its alias candidate for appellate review still points to the President, so the guard matcher abstains. It also cannot bind the order mentioned in the stay to all affected actions, resolve the end of review, or infer a compliance duration. All six candidate modal paths remain **Unknown**. Complete delivery, inspection and usable time remain open. The copying query still lacks a complete witness set.

### Rebuild after removing evidence

| Evidence retained | Field matches | Complete / available mention sets | Labeled dependencies recovered |
|---|---:|---:|---|
| First three documents | 25/29 | 7/7 | Both |
| Add August statement | 29/33 | 8/8 | Both |
| Add testimony | 30/35 | 8/8 | Both |
| Full packet | 32/40 | 8/9 | Both |
| Remove 1974 opinion | 19/26 | 5/6 | Stay only |
| Remove judicial accounts | 8/10 | 2/2 | Neither available |
| Remove presidential sources | 27/34 | 8/9 | Both |

Each run rebuilds aliases, candidates, guards and proofs. A removed label leaves the denominator. Coverage measures coexistence of the requested spans. It cannot establish legal authority, the reliability of an assertion, the precision of all six candidates or the truth of a proposition. The original conflict alerts remain unverified.

## What the operators do

The [applicability calculation](../geometric_reasoner/conditions.py) is separate from the signed closure over assertions. It evaluates a single candidate path. Each guard records the cue, clause offsets, signed witness IDs and whether opposing spans come from different origin groups. Event IDs point to hashed source passages. The validation pass checks bounds, references, witness roles and replay of the guard results.

- A prerequisite needs positive support for its stated polarity. A contrary observation blocks that path.
- An established exception suspends the path. An established end event expires it. Silence about an exception or end leaves it open. A nominal *pending* phrase preserves an unresolved endpoint.
- Opposed witnesses produce Conflict. Comparing two graphs marks an active path reopened when the new conflict has differing text and separate origins. This is a screening criterion for independence. Withdrawal rebuilds the graph.
- The day model takes the later of the initial start and each prerequisite's earliest qualifying witness. A path fits if the duration fits in the remaining days, including equality. Undated simple observations are treated as states in the current evidence snapshot. Explicit clock cutoffs use a common local calendar. A same-day observation without an hour cannot clear a 4 p.m. cutoff. A late observation alone cannot rule out an earlier occurrence.
- A negative modal never grants positive use. An embedded rule cannot establish usable authority. A permission or obligation cannot prove performance. Modals can also express probability or prediction, so these types remain candidates.

The guard matcher accepts a conservative subset of direct assertions with matching roles and predicates. It abstains on pronouns, changed aliases, unresolved complements and complex coordination. No general precedence between authorities is assumed. A time fit describes only the represented path.

## Reproduce

Prepare the parser and normalized packet using the [baseline instructions](nixon.md#reproduce). Then run from the checkout.

```sh
python -m discovery.nixon.evaluate /tmp/packet.json --check
python -m discovery.conditional /tmp/packet.json > /tmp/conditional-graph.json
python -m discovery.nixon.conditional_eval /tmp/packet.json --check
python -m unittest tests.test_conditions -v
```

The [English controls](../tests/test_conditions.py) isolate behavior that this historical packet cannot verify. For example, a team can start a two-day task between May 1 and May 6 after approval. Approval on May 4 leaves two days. On May 5 the permission still applies, with only one day left. A separate control adds an opposing sensor report, reopens the permission and removes that report to recover the original result. These are authored controls. The next transfer test should freeze this reader before supplying previously unseen texts, include plausible false matches and require a witnessed link between an action and its governing condition.
