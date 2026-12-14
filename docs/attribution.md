# Participant resolution and speech attribution

The reader can now show who is named, who reports a statement, who appears inside the statement, and who may have signed the document. These are **review candidates**. A quotation cannot prove its content. A signature alone cannot identify a drafter. The signed solver and ranking thresholds stay unchanged.

On a second historical volume the revised index found 294 more correct cross-document links at the cost of two more wrong links. **One person accounted for 279 of those additional correct links.** The original identity test failed. The evidence supports using the index to prioritize inspection. Automatic identity substitution remains unwarranted.

[Original reader and protocol](https://github.com/LadyElinor/GeometricReasoner/commit/aeafeb5edc201fcd4d1193bacfa0b1bcdb13989e) · [Locked reference and alignment](https://github.com/LadyElinor/GeometricReasoner/commit/7b4acd69f578ef8e200ddc8675d7250e67a83b20) · [First results](../reports/attribution.json) · [Second reader and plan](https://github.com/LadyElinor/GeometricReasoner/commit/a0c423c0d5d7857f0351f7571fa5e5fb7ca64684) · [Second reference](https://github.com/LadyElinor/GeometricReasoner/commit/67b74781867b1aac688b4da7881cdbb3f53fba4b) · [Second results](../reports/participants.json) · [Per-person audit](../reports/concentration.json)

## Inspect a claim

Use the optional Python 3.12 environment from the repository root.

```sh
python -m pip install -r discovery/requirements.txt
python -m discovery.participants examples/attribution.json
python -m discovery.participants examples/attribution.json --retain a b
python -m discovery.participants examples/attribution.json --withdraw c
```

In the [example](../examples/attribution.json), document a introduces Alice Morgan as the chair. The role mention points back to both the name and apposition. In b the speaker appears only as Morgan. With c present, two people could fit that surname. The reader retains a spelling-only candidate. With c withdrawn, the expansion has one available witness. No chronology is inferred from source order. Use an explicit allowlist for earlier states.

The [attribution reader](../discovery/attribution.py) records direct and indirect speech with cue, speaker, content offsets, parent reporting verbs and qualification flags. Nested negation and modal flags describe the reporting context. The speaker may remain unresolved. A local pronoun requires one available antecedent and no competing participant under a narrow English rule. Final-line names are candidate signatures. The [second index](../discovery/participants.py) adds `review_links` to the original output. Compare keys for review only. Inspect `basis` and follow `via` to the exact licensing mention. The original `person` field remains available to audit the failed first rule.

To include the witnesses alongside ranked comparisons, install the [vector dependencies](../discovery/similarity/requirements.txt) and add `--attribution` to `python -m discovery.review PACKET.json`. This attaches evidence after ranking. It leaves the original candidate pool, order, exclusions and graph intact.

## What was held out

The [Office of the Historian](https://github.com/HistoryAtState/frus/tree/e971439bc93cff20e2e72f7ed8a70118b336b954) supplied independent editorial references in two volumes of *Foreign Relations of the United States*. The tests use numbers 1–95 in each volume. The [Panama negotiations](https://history.state.gov/historicaldocuments/frus1977-80v29) yielded 94 historical documents and 1,520 linked mentions. The [energy crisis](https://history.state.gov/historicaldocuments/frus1969-76v36) yielded 86 documents and 537 linked mentions. Editorial notes and document-level headings were excluded. The readers receive ordinary text, opaque document IDs and origin groups. Only the scorer sees the XML names, person identifiers and signature boundaries.

An identity target is a pair of spans in different documents with the same editorial ID. Distinct IDs supply negatives. Missed mentions count against recall. Baselines use identical detected endpoints and either exact normalized wording or the previous English name binding rule. Pair precision is conditional on editorial coverage. Unannotated people are outside this score. The test concerns editorial identity links, not the underlying truth of reported events. The two volumes share an editorial format, and exposure during parser pretraining is unknown.

## First trial

The initial reader detected 1,330 of the 1,520 Panama spans but assigned only 392 a person key. It recovered 2,975 of 81,638 reference links with 13 wrong links. Pair F1 fell to **7.03%** against **85.23%** for the previous rule. The joint success criterion failed. Different middle initials, titles and abbreviations produced competing names. Withdrawing the later documents restored the exact early output, including its unresolved references. Extending the snapshot changed 255 earlier person keys.

The [DirectQuote release](https://github.com/THUNLP-MT/DirectQuote/tree/6dcd6f64f3e3553a71e8327a9678bdc75b66140e) by [Zhang and Liu](https://aclanthology.org/2022.lrec-1.752/) supplied manually annotated speech independently of the archives. We used the first 500 paragraphs of the single token file, including 286 without annotated quotations. The scorer pairs each directional label with the nearest annotated speaker on the indicated side. This tests the exact speaker mention, which can be a pronoun. It does not establish that person's identity.

| Joint quotation and speaker span | Correct / 233 | Extra predictions | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Nearest named person | 120 | 282 | 29.85% | 51.50% | 37.80% |
| Reporting clause | 99 | 125 | 44.20% | 42.49% | 43.33% |

Both methods assigned a speaker to 78 identical reference-linked quotation spans. On these, the reporting clause got 71 speakers right versus 65 by proximity. Across the full set the reader missed 126 quotation spans and assigned eight wrong speakers at otherwise exact spans. The higher F1 came with 21 fewer correct matches overall. No historical speech claims were scored using the archive's person tags alone.

## Second trial

We froze a separate revision before acquiring the energy volume. It allows a missing middle initial when the observed forms are compatible and filters some likely title tokens. It keeps identical spellings available for review when personal identity remains unresolved. Ambiguous pronouns have no shared spelling key. The separate rows below show the effect of excluding every spelling-only link.

| Energy records, 3,008 reference links | Correct | Wrong | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Exact wording | 1,675 | 19 | 98.88% | 55.68% | 71.25% |
| Previous alias rule | 1,804 | 20 | 98.90% | 59.97% | 74.67% |
| Revised review index | 2,098 | 22 | 98.96% | 69.75% | 81.83% |
| Excluding spelling-only | 1,438 | 16 | 98.90% | 47.81% | 64.46% |

For the 757 pairs with different wording the revised rule found 423 correct and three wrong, compared with 129 correct and one wrong previously. For example, the record links Robert Ellsworth in document 2 to Ellsworth in 60. The reader also incorrectly linked Abbot Smith in 8 to a different Smith in 66. It missed the connection between RN and Nixon. The [report](../reports/participants.json) gives the source offsets.

The exploratory [concentration check](../discovery/transfer/concentration.py) counted each of the 42 people with cross-document positives equally. Mean recall rose from 50.97% to 54.09%. Five improved, three declined and 34 were unchanged. For [Peter Flanigan](https://history.state.gov/historicaldocuments/frus1969-76v36/persons), the count rose from 357 to 636 of 775. Excluding his pairs from the tally leaves a net gain of 15 correct links. This is a recount, not a retraining or source withdrawal. Pairs share endpoints and are statistically dependent.

On exposed Panama material, revised review F1 was 85.20% compared with 85.23% previously. No consistent advantage across volumes was established. The reader located 12 of 28 Panama signature spans with two wrong guesses and 19 of 37 energy spans with zero wrong guesses. In the first Panama test ten located signatures had at least one correct cross-document link and no wrong links. The reports distinguish locating a signature from resolving its identity.

The first 48 numbered documents of each volume formed an earlier snapshot. Rebuilding from only those records matched selection from the full collection. Restoring all records in reverse order reproduced the full output. This checks removal and ordering. It cannot establish that the historical participants knew those facts at a given time.

## Reproduce

No historical documents or news passages are redistributed. Downloads are pinned and hash-checked. Run from the repository root with the optional English parser installed.

```sh
export OPENBLAS_NUM_THREADS=1
base=https://raw.githubusercontent.com/HistoryAtState/frus/e971439bc93cff20e2e72f7ed8a70118b336b954/volumes
curl -fsSL "$base/frus1977-80v29.xml" -o /tmp/panama.xml
curl -fsSL "$base/frus1969-76v36.xml" -o /tmp/energy.xml
curl -fsSL https://raw.githubusercontent.com/THUNLP-MT/DirectQuote/6dcd6f64f3e3553a71e8327a9678bdc75b66140e/data/truecased.txt -o /tmp/truecased.txt
python -m discovery.transfer.benchmark /tmp/panama.xml /tmp/truecased.txt --check
python -m discovery.transfer.followup /tmp/panama.xml /tmp/energy.xml --check
python -m discovery.transfer.concentration /tmp/energy.xml
python -m unittest discover
```
