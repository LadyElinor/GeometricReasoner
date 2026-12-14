# Which Morgan spoke?

This page describes the frozen benchmark. For current review use [guarded identity suggestions](guarded.md). The ranked `--identity` command now applies those additional checks.

Two accounts describe a director named Morgan taking different positions on a plan. Both use the same role and surname. In the [example](../examples/identity-review.json), one account is close in time to a document naming Alice Morgan. The other is close to one naming Ben Morgan. The reader shows the two alternatives and why it prefers a different candidate in each account. Neither the officeholder nor a contradiction is established by these clues.

**The combined reader improved equal-person F1 from 66.29% to 76.19% across 127 person–volume observations.** Detecting more occurrences alone reached 75.95%. Context helped distinguish some people with shared names, but its marginal benefit varied. All links are for inspection and have no effect on signed proofs, authority or ranking.

[Reader and protocol frozen before acquisition](https://github.com/LadyElinor/GeometricReasoner/commit/4454381836e0c7c0a8a14bcc5429e880aa942894) · [External references locked before scoring](https://github.com/LadyElinor/GeometricReasoner/commit/c9ca465a2f54f047dc875a9f78ad459cce6f2348) · [Per-person reports](../reports/identity) · [Controls](../tests/test_identity.py)

## Inspect the evidence

Use Python 3.12 from the repository root. The identity command needs only the English discovery environment. Ranked review additionally needs the vector environment.

```sh
python -m pip install -r discovery/requirements.txt
python -m discovery.identity examples/identity.json
python -m discovery.identity examples/identity.json --through 2024-05-02
python -m discovery.identity examples/identity.json --withdraw b
python -m pip install -r discovery/similarity/requirements.txt
python -m discovery.review examples/identity-review.json --identity
```

The [reader](../discovery/identity.py) accepts only source ID, origin and plain text. Each decision traces the best occurrence for each distinct full name through its source and character offsets. An unresolved spelling can still invite pairwise inspection. That fallback cannot connect two different selected identities through a third, unresolved mention. The comparison function explicitly tests each pair. The optional review command attaches alternatives to ranked witnesses after retrieval.

The previous name index supplies the starting candidates. A second detection pass finds capitalized occurrences of observed short forms, with exclusions for compound modifiers, previously occupied names and some non-person uses. Both passes can misidentify people. The reader uses four signals.

- **Time.** A complete date on a short opening line supplies a distance in days. Proximity adds up to two points. A gap above 730 days subtracts two. Dates alone cannot choose between people. The inclusive `--through` filter removes undated and later sources before parsing. Document dates are proxies for availability. For known historical knowledge sets use `--retain`.
- **Institutional position.** A nearby title or apposition, including a unit when both passages name one, contributes 16 points for a match or subtracts seven for a mismatch. The strong weight makes errors in title recognition important. It cannot establish tenure.
- **Surrounding participants.** Up to two other shared last-name strings within 500 characters add three points each. Their identities need not be known. They are weak clues.
- **Document context.** The same document adds four points. Up to three shared content words within 240 characters add one each. A matching first name immediately before a parenthesized surname adds 20.

The strongest supporting passage for each name competes with the other names. A contextual choice requires six points, a three-point margin, qualifying evidence beyond dates and no title conflict in the winning passage. Thresholds are heuristics chosen on development records. The output distinguishes a contextual choice, an unchanged prior candidate, an unresolved spelling and a title conflict. Scores are not probabilities. Rebuilding a snapshot also rebuilds the roster and contextual features.

## Evaluation with equal weight for each individual

The two new Office of the Historian volumes cover [China](https://history.state.gov/historicaldocuments/frus1977-80v13) and [foreign economic policy](https://history.state.gov/historicaldocuments/frus1977-80v03). We used documents numbered 1–95 in each, excluding editorial notes. All labels and markup were kept out of the reader. The same editorial series was used in development. The volumes are new to this test, and pretraining exposure is unknown.

Every reference identity with mentions in at least two documents receives one score. Exact span matches in different documents sharing an editorial identifier are positives. For person i, F1 equals 2 times correct links divided by the sum of reference links, correct links and wrong links touching i. Missed people score zero. Each wrong link counts against both affected individuals and once in overall error totals. People observed in only one document still contribute errors, but lack a positive cross-document denominator. IDs are local to a volume. A person who appears in both volumes can contribute once in each.

| Fresh packet | Documents | Eligible people | Previous F1 | Detection alone | Context on original mentions | Combined F1 | Improved / declined / tied |
|---|---:|---:|---:|---:|---:|---:|---:|
| [China](../reports/identity/china.json) | 93 | 79 | 69.23% | 76.57% | 69.13% | 76.48% | 18 / 7 / 54 |
| [Foreign economic policy](../reports/identity/economy.json) | 91 | 48 | 61.46% | 74.92% | 62.25% | 75.71% | 13 / 1 / 34 |
| Equal-weight total | 184 | 127 | 66.29% | 75.95% | 66.53% | 76.19% | 31 / 8 / 88 |

The combined method passed the predeclared comparison with the previous index. Excluding the largest individual gain in each volume left gains of 6.06 and 12.43 percentage points respectively. Context beat detection alone only in foreign economic policy. In China, the combined method reduced wrong pairs from 388 to 164 while correct pairs fell from 47,791 to 47,224. Pair F1 therefore declined even as the equal-person measure rose. In economic policy the combined method found 10,400 correct links versus 6,007, with zero wrong links among the tagged endpoints. This cannot establish precision on untagged passages.

| Change to combined method | China, equal-person F1 | Economic policy, equal-person F1 |
|---|---:|---:|
| Remove time | 76.48% | 75.71% |
| Remove position | 76.24% | 75.75% |
| Remove surrounding participants | 76.29% | 75.31% |
| Remove document context | 76.45% | 75.20% |
| Exclude all spelling-only comparisons | 50.13% | 51.38% |

The date control resolves the authored example. These historical results show no measurable benefit from dates at the displayed precision. Removing position increased wrong pairs in China from 164 to 474. The high scores depend on allowing tentative spelling matches for review. They cannot be read as verified identity accuracy.

## A problem in the independent reference

A [post hoc audit](../reports/identity/label-audit.json) found one multiword spelling assigned to competing IDs across the four packets. In the China volume, [document 5](https://history.state.gov/historicaldocuments/frus1977-80v13/d5) and [document 41](https://history.state.gov/historicaldocuments/frus1977-80v13/d41) identify Jimmy Carter as president. The [first XML link](https://github.com/HistoryAtState/frus/blob/e971439bc93cff20e2e72f7ed8a70118b336b954/volumes/frus1977-80v13.xml#L14209) points to the ID for Chip Carter. The [second](https://github.com/HistoryAtState/frus/blob/e971439bc93cff20e2e72f7ed8a70118b336b954/volumes/frus1977-80v13.xml#L19912) points to Jimmy Carter. The [directory](https://github.com/HistoryAtState/frus/blob/e971439bc93cff20e2e72f7ed8a70118b336b954/volumes/frus1977-80v13.xml#L11915-L11921) distinguishes the two.

All original scores stand. A sensitivity check excluded both IDs from scoring while holding predictions fixed. For the remaining 77 people, China F1 was 69.05% previously, 76.59% with detection alone and 77.35% combined. This reverses the small comparison with detection alone. The audit flags inconsistent references for review and does not settle every disputed occurrence.

## Exposed cases and reproducibility

On the [Panama](../reports/identity/panama.json) development set, equal-person F1 rose from 64.24% to 71.15%. Wrong links touching each of two frequently confused Browns fell from 692 to 84. On [energy](../reports/identity/energy.json), F1 rose from 59.28% to 69.84% while wrong pairs increased from 22 to 35. Both were used to develop the rules. All four packets reproduced the earlier snapshot after withdrawal of records above 48 and reproduced the entire result on reverse restoration.

```sh
export OPENBLAS_NUM_THREADS=1
base=https://raw.githubusercontent.com/HistoryAtState/frus/e971439bc93cff20e2e72f7ed8a70118b336b954/volumes
mkdir -p /tmp/identity
curl -fsSL "$base/frus1977-80v13.xml" -o /tmp/identity/china.xml
curl -fsSL "$base/frus1977-80v03.xml" -o /tmp/identity/economy.xml
curl -fsSL "$base/frus1977-80v29.xml" -o /tmp/identity/panama.xml
curl -fsSL "$base/frus1969-76v36.xml" -o /tmp/identity/energy.xml
for case in china economy panama energy; do
  python -m discovery.transfer.identity_eval "$case" "/tmp/identity/$case.xml" --check
done
python -m discovery.transfer.label_audit /tmp/identity
python -m unittest discover
```
