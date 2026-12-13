# What transferred to the Pentagon Papers case?

The Challenger extractor found **zero** legal claims. The graph solver could be reused once supplied with new source roles, rules and observations. A legal reader written for selected passages matched **39 of 40** frozen targets. Rereading one scan brought that to 40. Two meaning-preserving edits each broke at least one conclusion.

This is an exposed development case. I read the documents and inspected OCR when labeling them, then committed the [targets and protocol](https://github.com/LadyElinor/GeometricReasoner/tree/7c3a9416491888575b79519e6f39b15ceb181653/cases/pentagon) before implementing the legal reader. The same author wrote both. There is no independent annotation, blinded score or estimate of performance on another case.

## Evidence and rulings

The [official decision](https://www.govinfo.gov/content/pkg/USREPORTS-403/pdf/USREPORTS-403-713.pdf#page=2) at 403 U.S. 714 supplies the shared rule and both outcomes. The government failed to justify the requested restraints. The case graph requires the per curiam text for those conclusions. Reporter dates and separate opinions have distinct roles even though they occupy the same file.

| Branch | Lower order of June 23, 1971 | Supreme Court action on June 30 |
|---|---|---|
| Times | [Second Circuit](https://law.justia.com/cases/federal/appellate-courts/F2/444/544/340930/) ordered further review with a limited stay | Reversed and remanded with directions to affirm the district court |
| Post | [D.C. Circuit](https://law.justia.com/cases/federal/appellate-courts/F2/446/1327/140566/) affirmed denial of a preliminary injunction | Affirmed |

The Court vacated its June 25 stays. The elapsed intervals to decision were 17 calendar days from the first Times publication, 15 from the Times suit, five from entry of the Supreme Court stays and four from argument. These intervals measure different events. They do not establish a continuous 17-day restraint. The appellate orders use decision dates printed in the text, which differ from dates in the host metadata.

The [government brief](https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/usbrief.pdf#page=3) predicts harm from further publication. The [Times brief](https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/nytbrief.pdf#page=15) also reports a government affidavit alleging prejudice from material already printed. The [Post brief](https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/wpbrief.pdf#page=30), [congressional amicus brief](https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/amicibrief.pdf#page=4) and [oral argument](https://nsarchive2.gwu.edu/NSAEBB/NSAEBB348/argument.pdf#page=57) retain their own positions. At 403 U.S. 730–731 Stewart declines to find certainty of damage and White expects substantial public damage while concluding that the showing falls short. Neither establishes actual injury.

**Actual harm remains Unknown.** The model has no extractor for verified outcomes in these filings. The solver reserves separate inputs for independently established injury or absence. [Part I](https://nara-media-001.s3.amazonaws.com/arcmedia/research/pentagon-papers/Pentagon-Papers-Part-I.pdf) bears a 2011 declassification mark. The [announcement](https://www.archives.gov/press/press-releases/2011-225) is prospective, and the [catalog](https://www.archives.gov/research/pentagon-papers) confirms complete availability. This reopens the opportunity to compare particular claims with the released record. Establishing consequences would require matching passages actually published in 1971 to contemporaneous evidence of specific effects. The experiment does not perform that investigation or evaluate the full study.

## Source withdrawals

| Removed | Effect under the declared proof rules |
|---|---|
| Both appellate orders | Both final results survive. Neither chain through an original lower order survives. |
| Per curiam alone | Both final results and stay vacatur become unknown. Repeating a concurrence cannot restore them. |
| All judicial records | The government forecast, attributed claim of past injury and Post challenge remain. Neither disposition survives. |
| Government brief | Direct government forecast drops out. The Times account of an affidavit remains a secondary attribution. |
| Newspaper briefs | The affidavit attribution drops out. Oral challenge survives. |
| Amicus brief | No change to the disposition. Its opposition is a separate recorded position. |
| Later archive material | Both 1971 results survive. The documentary comparison loses its evidence. |

The [receipt](../reports/pentagon.json) includes individual proofs, all ten withdrawals, normalized text hashes, both OCR readings, controls and character offsets. Agreement with applying the same rules to the manual graph checks propagation only. The parties refer to many of the same events. Multiple mentions do not establish source independence.

## Reading errors and controls

- The unchanged reader at revision 49e8200 emitted nothing with native filenames or with each document supplied under every recognized Challenger name. Its vocabulary cannot express the new relations. This is a domain transfer failure.
- The adapted reader searches predefined page and speaker regions with case-specific patterns. It received no labels at runtime. Each target is a source role, predicate and typed value. A wrong value counts as one missed and one extra tuple. All 40 targets were attempted. The first pass scored 97.5% precision and recall.
- At 170 dpi, OCR on government PDF page 3 yielded June 18, 14, 15. The conflicting start dates block the publication interval. A targeted retry designed after inspecting this error rasterizes that page at 300 dpi. The resulting June 13, 14, 15 sequence agrees with the scan. The retry checks ordering without copying a date from the reference. This correction is specific to the observed problem.
- Changing either remedy in a copy removes just that branch. Removing agreement on the government's burden removes both. Moving the decision a day earlier shortens all intervals by one day. In contrast, replacing *agree* with *concur* loses both results, and replacing *therefore* with *accordingly* loses the Post result. The original wording is doing substantial work.

## Reproduce

From the checkout use Python 3.11+, curl, Poppler and Tesseract with English data. This run used pdftotext 25.03.0, pdftoppm 26.05.0 and Tesseract 5.5.0. Fetching reads seven PDFs and four HTML sources. OCR covers all 238 pages of the five image-only PDFs. The text layers supply the official opinion and Part I. Labels cover selected passages only.

```sh
python -m cases.pentagon.corpus /tmp/papers --fetch
python -m cases.pentagon.transfer /tmp/papers/pages.json
python -m cases.pentagon.extract /tmp/papers
python -m cases.pentagon.evaluate /tmp/papers --check
python -m unittest discover
```

Omit `--fetch` for a populated cache. PDF byte hashes are pinned. HTML fingerprints cover the normalized extracts. Inspect primary spans in `pages.json` with `pages[source][page-1][start:end]`. Revised government page 3 spans use the higher-resolution text from `retry_series`. Reproduction can fail if a host changes content or a different OCR version segments it differently. Run the evaluator without `--check` to inspect a fresh result. The core tests run offline from the committed receipt.
