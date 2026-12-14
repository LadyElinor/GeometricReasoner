# Which passages should a reviewer inspect?

**Prioritize passages with identifiable actors and objects.** On 15 inspections per method, two reviewers credited 7 and 5 pairs using contextual similarity with this priority. Giving predicate similarity the same priority yielded 7 and 6 in a follow-up check. This pilot provides no evidence of an incremental benefit from the contextual calculation.

[Protocol frozen before scoring](https://github.com/LadyElinor/GeometricReasoner/commit/0bb867890cc9e5736265f679e5cc48c9f7b7d657) · [Scoring and evidence](../reports/review.json) · [Reviewer one](../discovery/review/judge1.json) · [Reviewer two](../discovery/review/judge2.json) · [Tests](../tests/test_review.py)

## Try it

Use Python 3.12 with the [optional discovery dependencies](../discovery/similarity/requirements.txt). The core solver still uses only the standard library.

```sh
python -m pip install -r discovery/similarity/requirements.txt
python -m discovery.review examples/similarity.json
python -m discovery.review examples/similarity.json --retain a b
python -m discovery.review examples/similarity.json --withdraw c --method row
```

Every displayed pair includes both source passages, normalized offsets, verb locations, proposition identifiers, name bindings and the first applicable exclusion. In this example the denial of funding can be inspected alongside the financing statement. The polarity veto stays visible. A missing veto means only that this set of checks found no reason to block the comparison. No score merges propositions, asserts a conflict, changes a deadline or enters a proof.

## Four ways to rank the same pairs

The [previous experiment](similarity.md) excluded all 3,859 comparisons before scoring. We kept that reader intact and exposed its candidate pool for a separate inspection command. Candidates need different documents and predicates, with matching names in corresponding roles. This restriction misses relationships involving new participants or different descriptions. The predicate baseline here ranks before the veto.

1. **Predicate** uses the cosine of two frozen English verb vectors.
2. **Row** concatenates the unit verb vector with separate normalized means for actor, object and all known words in the sentence. Missing blocks contribute zeros. The full row is normalized. Word order within each mean is lost. A sentence can cover more than one event.
3. **Context** samples up to 128 event IDs by seeded hash, skipping missing verb vectors. Each row is represented by its similarities to those anchors, centered by subtracting that row's mean similarity. Its score averages profile cosine and row cosine. Constant profiles fall back to row cosine. A query can be an anchor. No labels are available to this calculation.
4. **Structured** sorts the context results into two tiers. The first requires one actor and one object in each proposition and no opaque reference flag. Even this tier can contain ambiguous, conditional and reported claims.

The code returns separate polarity, modal, condition, time and embedding flags and the complete sentence. Similarity can still lose a negation or confuse opposite actions. The signed graph and source spans remain authoritative.

## Retrospective pilot

The [67 pairs](../discovery/review/pairs.json) comprise all 37 eligible explicit pairs and a deterministic sample of 30 pairs where both propositions have opaque references. There are 11 Challenger, 35 Pentagon Papers and 21 Nixon items. Mixed and multiple-role pairs are absent from the labeled sample. This deliberately enriched pool cannot estimate precision over all historical pairs.

Two separate AI reviewers received shuffled IDs and sentences with only the target verbs marked. They worked on the same platform in a shared workspace with separate instructions to read only the worksheet. They saw no scores or method identities. The [digests](../discovery/review/freeze.sha256) record the two submissions and the pair key. This is a same-model assessment on previously examined material. External custody and human annotation remain untested.

Each method returns five pairs per case from the labeled subset. The cost is one pair inspection. Runtime and token cost are unmatched. Scores below count useful relationships, including equivalence or explicit conflict. Unresolved references stay in the denominator.

| Method | Reviewer | Challenger | Pentagon Papers | Nixon | Useful / inspected | Unrelated | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Predicate | 1 | 0 | 2 | 1 | 3/15 | 6 | 6 |
| Predicate | 2 | 0 | 2 | 1 | 3/15 | 7 | 5 |
| Row | 1 | 0 | 2 | 2 | 4/15 | 5 | 6 |
| Row | 2 | 0 | 2 | 2 | 4/15 | 6 | 5 |
| Context | 1 | 0 | 2 | 0 | 2/15 | 7 | 6 |
| Context | 2 | 0 | 2 | 0 | 2/15 | 7 | 6 |
| Structured | 1 | 1 | 3 | 3 | 7/15 | 1 | 7 |
| Structured | 2 | 0 | 3 | 2 | 5/15 | 2 | 8 |

Both the row and structured methods cleared the predeclared threshold for further evaluation. An [exploratory recount](../discovery/review/diagnostic.py) then used the explicit-role priority with either predicate or row cosine. Both yielded 7/15 and 6/15. The most useful next comparison is a separately labeled packet with that simpler priority rule as the baseline.

Reviewers agreed on 60 of 67 labels. Each marked one pair equivalent, on **different pairs** (p11 and p28). Neither identified a same-scope contradiction. Every useful result in the four primary top-five lists was related but distinct. We cannot estimate contradiction recall or validate automatic equivalence. Examples illustrate the distinction.

- **p21, Pentagon Papers.** Seeking a restraining order and obtaining it merit comparison. A request alone cannot establish success.
- **p24, Challenger.** One reviewer linked the reported concern to weather. The other found the subject missing. The specific connection remains unresolved.
- **p59, Nixon.** Similar appearances on different dates had different purposes. Reviewers disagreed about their usefulness for comparison.

## Withdrawal and time

Use an explicit source allowlist for an earlier snapshot. The caller must establish availability dates. The tool does not infer them from document order. Without an allowlist the packet is retrospective. The benchmark uses the prior normalized files and their origin groups. Archive chapters and exhibits do not establish independent origins simply by having different file IDs.

Each call selects sources before building aliases, propositions, anchors and coordinates. Frozen word vectors are shared. No fitted projection or context cache crosses snapshots. The benchmark checks graph hashes before and after ranking, compares withdrawal against construction from retained inputs, and requires exact recovery after restoring the full packet in reverse input order.

| Packet | Removed | Scored / pool | Scored after removal | Common pairs whose context score changed | Context top five retained among common pairs |
|---|---|---:|---:|---:|---:|
| Challenger | Commission volume I chapters 2, 4 and 5 | 2,135/2,223 | 2 | 2/2 | 2/2 |
| Pentagon Papers | Supreme Court opinions | 581/604 | 400 | 400/400 | 3/5 |
| Nixon | Supreme Court opinion | 944/1,032 | 905 | 905/905 | 4/5 |

Across the full pools 199 pairs lacked a predicate vector, including one of the 67 labeled items. All 1,307 pairs scored on both sides of withdrawal changed their contextual score at eight decimal places. This measures dependence on the sample and says nothing about the truth of the propositions. Restoring the sources reproduced every original score. Changing the sampling seed from 42 to 7 or 99 preserved three to five of the top five contextual pairs per packet, and four to five with explicit-role priority.

The report separates full-pool rankings and their sampling sensitivity from the labeled inspection scores. Controls reopen a supported proposition after an independent denial and recover its prior state on withdrawal. The original historical replays separately check temporal and residual outcomes. Unchanged results demonstrate preservation. They cannot establish that retrieval independently recovered those conclusions.

## Optional SAP backend

The measured context method is a lightweight experiment inspired by [SAP CASE](https://github.com/SAP-samples/case/tree/cbf7861bc8e82d155acc85d770a2f2e4346e81cd). The [paper](https://arxiv.org/abs/2608.03565) measures tabular prediction. Its model weights require separate [access and terms](https://huggingface.co/SAP/CASE). No checkpoint results are reported here.

With an authorized local checkpoint and the pinned upstream package in a separate environment, compare the header-only and contextual modes on the same retained data.

```sh
python -m pip install -r discovery/requirements.txt
python -m pip install 'case @ git+https://github.com/SAP-samples/case.git@cbf7861bc8e82d155acc85d770a2f2e4346e81cd'
python -m discovery.review examples/similarity.json --case-dir /path/to/CASE --method context --header-only
python -m discovery.review examples/similarity.json --case-dir /path/to/CASE --method context
```

The [bridge](../discovery/review/sap.py) uses candidate events only, one row per occurrence, with separate fields for signs and qualifiers. It rebuilds a fresh transformer with no target labels or PCA. It checks the full query length, reserves space for the longest row, and caps the number of context rows conservatively. Anchor order follows the pinned serializer. Record the checkpoint revision separately for a reproducible run. The bridge has been exercised with a stand-in model. Real checkpoint inference remains unverified.

## Reproduce

Follow the [source preparation steps](similarity.md#reproduce). Set the thread limits as described there.

```sh
python -m discovery.review.benchmark /tmp/rogers /tmp/papers /tmp/packet.json --check
python -m discovery.review.diagnostic
python -m cases.semantics.replay /tmp/rogers /tmp/papers --check
python -m discovery.nixon.context_eval /tmp/packet.json --check
python -m unittest discover
```
