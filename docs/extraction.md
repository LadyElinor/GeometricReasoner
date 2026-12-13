# Reading the Challenger records

The [extractor](../cases/extraction/extract.py) reads four NASA HTML documents and six scans. The [scorer](../cases/extraction/compare.py) separately loads the reference graphs. Results are reproducible on this exposed example. I wrote and adjusted the rules after seeing the case, including its expected answers. This measures how well a small rule set reconstructs one packet. It cannot estimate performance on unfamiliar documents.

## What changed on checking the sources

The [original packet](../cases/extraction/reference-3f8171e.json) at commit 3f8171e attributed a four-manager poll to Boisjoly’s notes. The [typed first sheet, exhibit 2/14-17, 7 of 22](https://www.nasa.gov/wp-content/uploads/static/history/rogersrep/v4p684a.jpg) records an initial delay recommendation and his disagreement with parts of the written go. [Sheet two](https://www.nasa.gov/wp-content/uploads/static/history/rogersrep/v4p684b.jpg) does not establish the poll count. The [handwritten February summary](https://www.nasa.gov/history/rogersrep/v4p681.htm) is a separate exhibit. The corrected graph asks whether the written go was personally contested. The poll count remains unverified in this source. The historical score keeps the original target.

## Results

| Comparison | Matched / predicted source claims | Matched / reference claims | Exact values | Full answers and qualifications |
|---|---:|---:|---:|---:|
| Original | 21/23 | 21/22 | 6/6 | 20/22 |
| Corrected | 22/23 | 22/22 | 6/6 | 22/22 |
| Corrected, five interpretation links disabled | 17/18 | 17/22 | 6/6 | 19/22 |

A source claim is a distinct record ID paired with a signed fact. The scorer counts each fact once per record, even when multiple spans support it. The extra claim against the corrected graph is the initial delay recommendation in Boisjoly’s notes. It repeats the position already attributed to the chart. An extra edge need not be a historical error. The six values are the threshold, joint estimate and uncertainty, contact time, meeting time and liftoff. The evening and morning dates and Eastern offset for the first two clocks are supplied context. Only their clock readings come from the passages.

The original mismatch affects both the supposed poll and the conclusion combining it with dissent. The corrected run agrees on all 22 queries in the full packet and four withdrawals. This includes agreements on Unknown. Both graphs use the same solver and deduction rules. Timing and residual policy are checked separately. The approximately 570 minutes to a review meeting leave the time needed to stop launch unresolved.

Four links turn recommendations or objections into signs of evidential sufficiency. A fifth connects Lovingood’s [attachment descriptions](https://www.nasa.gov/history/rogersrep/v5p942.htm) to the direction of the oral recommendation. The program reads the typed attachment key instead of deciphering the handwritten reversal. Disabling those links leaves sufficiency, launch acceptability and oral receipt unknown. Even the remaining links depend on human choices about source scope, actors and vocabulary.

## Reproduce

Use Python 3.11+ and Tesseract with English data. The recorded run used Tesseract 5.5.0. From the repository root run

```sh
python -m cases.extraction.extract /tmp/rogers --fetch > /tmp/observations.json
python -m cases.extraction.compare /tmp/observations.json
python -m cases.extraction.check /tmp/rogers
python -m unittest discover
```

The first command downloads missing files and checks [pinned hashes](../cases/extraction/sources.sha256). Omit `--fetch` to stay offline. A changed archive or different OCR output can prevent exact reproduction. The [observations](../reports/challenger-extraction.json) store URLs, byte and normalized text hashes, and zero-based half-open character offsets. Inspect a span with `read(cache)[filename][start:end]` using `cases.extraction.read.read`. The [scores](../reports/challenger-score.json) can be recomputed offline by passing the observations file to the second command.

The check also edits copies in memory. It changes the recipient, negates retrieval, reverses the call direction, changes the response and written recommendations, and moves the joint estimate and call time. Unsupported variants abstain. The 15-minute clock shift reduces the review interval to 555 minutes. Passing these checks establishes sensitivity to selected edits only. Fixed names, bounded text windows, OCR spelling variants and document-specific wording limit generalization. A prospective evaluation needs frozen rules and independently labeled new records.
