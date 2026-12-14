# Can a linear edit recover paraphrases?

**Both proposed edits failed validation.** The optional reader uses cosine similarity to suggest pairs for review. It leaves the checkpoint, proposition IDs, signed proofs and authority decisions unchanged.

[Protocol and controls frozen before fitting](https://github.com/LadyElinor/GeometricReasoner/commit/8c0ba9c31455e8a0dc7639d445e88e55b4b093a2) · [Scores and evidence spans](../reports/similarity.json) · [Numerical solver](../discovery/similarity/geometry.py) · [Regression tests](../tests/test_similarity.py)

## Try the reader

The experiment runs separately from the standard-library solver. Use Python 3.12 and a virtual environment. The optional install includes two word-vector tables, with a roughly 400 MB download for the large model alone.

```sh
python -m pip install -r discovery/similarity/requirements.txt
python -m discovery.similarity examples/similarity.json --vectors lg --show-blocked
```

In the [example](../examples/similarity.json), two documents describe sponsors funding or financing a program. The large model suggests reviewing the pair at 0.605. A third document denies funding. The same similarity would apply to that comparison, but polarity blocks it. Every suggestion identifies both sources, their hashes, the sentence and verb offsets, proposition IDs and relevant name bindings. To withdraw evidence, run again on the retained documents. No saved neighbor list enters inference.

The [reader](../discovery/similarity/reader.py) considers different verbs across documents with matching actor and object names in their respective roles. It withholds ambiguous or missing roles, embedded claims, conditional and modal statements, and differences in polarity, tense, time, number, modifiers or clause content. It abstains on unavailable vectors and identical vectors for distinct predicates. The optional audit prints up to three high-similarity blocked pairs with explicit roles. Each reason is the first applicable veto. Neither a suggestion nor a blocked example becomes a premise.

## What the edit protects

This is a small adaptation of the linear algebra in [Lin Yao, arXiv 2611.34612v4, sections 3.2–3.4](https://arxiv.org/abs/2611.34612v4). It fits a readout over frozen word vectors. It does not rewrite the English parser or reproduce the paper's neural benchmark.

Each pair of normalized predicate vectors gives a symmetric feature row containing a constant, their cosine and their 300 absolute coordinate differences. The starting readout gives cosine. For fit rows X, labels y, initial weights w and protected rows K, solve

```text
minimize  ||X(w + delta) - y||² + 0.1 ||delta||²
subject to  K delta = 0
```

The solver projects away the row space of K before fitting by singular value decomposition. It reports the minimum unregularized squared error attainable in the permitted directions and the actual regularized fit's squared error. These values apply to the observed rows. They cannot certify transfer to new words. Preserving a protected score can also preserve an error.

The medium vectors gave identical feature rows to the related and distractor comparisons for two training triples, *accept / approve / reject* and *fix / repair / damage*. Each collision forces at least 0.5 squared error for opposite binary labels. The larger table distinguished both. The protected fit kept the eight designated scores within the 1e-9 tolerance for both tables. Reported values are rounded to ten decimal places.

| Vector table | Free error floor | Protected error floor | Largest free change on protected scores | Validation, cosine | Validation, protected |
|---|---:|---:|---:|---:|---:|
| Medium | 1 | 2 | 0.754 | 3 / 0 | 4 / 1 |
| Large | 0 | 0 | 0.213 | 3 / 2 | 4 / 3 |

The last two columns count related pairs retrieved / distractors retrieved, six of each. The frozen rule required more positives, zero distractors and preservation within tolerance. Both edits improved positive coverage at the cost of extra false positives. The reader retains the baseline for review only.

## Held-out results

The 34 [authored triples](../discovery/similarity/controls.json) split into 12 fit, four protected, six validation and 12 test examples with disjoint verb vocabularies. Each pairs a related verb and a distractor with the same reference. A related term can be narrower. All examples share a sentence template. These are development controls, with no independent annotation or unseen-domain claim.

| Cosine baseline | Related verb ranked higher | Related pairs at 0.5 | Distractors at 0.5 | After parsing, related / distractor |
|---|---:|---:|---:|---:|
| Medium | 6/12 | 2/12 | 0/12 | 1 / 0 |
| Large | 10/12 | 6/12 | 2/12 | 5 / 2 |

The large model suggested *shorten / lengthen* and *win / lose*. These opposite actions are a concrete reason to keep similarity out of the proof graph. The parser also withheld *slice / cut* on tense. Abstentions remain in the denominators.

## Historical replay

| Packet | Events | Cross-document pairs with matching role names and different verbs | Suggestions |
|---|---:|---:|---:|
| Challenger | 8,488 | 2,223 | 0 |
| Pentagon Papers | 11,145 | 604 | 0 |
| Nixon | 6,557 | 1,032 | 0 |

**Every historical comparison stopped before vector scoring.** The experiment found no new historical equivalences. The candidate counts include unresolved pronouns and repeated names. No historical paraphrase recall can be inferred. A separate diagnostic in the Pentagon Papers packet found high similarity between *threaten* and *endanger* inside qualified language. It also found *seek* and *obtain*, which carry different implications. Future work should test attribution and embedded propositions against independently labeled pairs before relaxing any exclusion.

The [benchmark](../discovery/similarity/benchmark.py) builds each graph from normalized records and compares its digest before and after each retrieval pass. NASA and Pentagon documents are conservatively grouped by packet for origin metadata. Nixon uses the existing manifest. The historical cases were already exposed. The report includes normalized hashes, opaque source-to-file mappings, first veto counts and diagnostic offsets.

## Reproduce

Use the tools in the [Challenger](extraction.md), [Pentagon Papers](pentagon.md) and [Nixon](nixon.md) guides. OCR and PDF text extraction versions affect offsets. The final check requires matching normalized inputs.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1
python -m cases.extraction.extract /tmp/rogers --fetch > /tmp/observations.json
python -m cases.pentagon.corpus /tmp/papers --fetch
python -m discovery.corpus discovery/nixon/sources.json /tmp/nixon > /tmp/packet.json
python -m discovery.similarity.benchmark /tmp/rogers /tmp/papers /tmp/packet.json --check
python -m cases.semantics.replay /tmp/rogers /tmp/papers --check
python -m discovery.nixon.context_eval /tmp/packet.json --check
python -m unittest discover
```
