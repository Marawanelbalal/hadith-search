# Arabic hadith evidence retrieval: benchmark snapshot

This release pairs the [main README results](../../../README.md#arabic-benchmark-results) with the inputs needed to recompute the retrieval scores. The result snapshot was generated on 3 December 2026. Its grades come from GPT‑6.1 Sol (`cx/gpt-6.1-sol`).

| File | Contents |
| --- | --- |
| [`queries.json`](queries.json) | The exact 50 Arabic query strings used in the runs, with IDs, query intent, subset, and source notes. The file records that independent answerability and prior-exposure review were pending. |
| [`ranked-ids.json`](ranked-ids.json) | `query_id → system → [hadith_id, …]`, in rank order, with up to 100 IDs per run. Exported from the saved depth-200 rankings. |
| [`dense-models.json`](dense-models.json) | Checkpoints, revisions, query recipes, and source corpus and chunk hashes for the eight dense runs. |
| [`grades.json`](grades.json) | `query_id → hadith_id → grade` for the 20,384 scored pairs in the depth-100 pool. Grade 0 means irrelevant, 1 partial evidence, 2 direct evidence. A missing key means unjudged. |
| [`scores.json`](scores.json) | Original summary and per-query metrics, grade counts, missing-pair counts, and paired bootstrap comparisons. Hashes refer to the original local inputs, before the compact export. |
| [`judge-comparison.json`](judge-comparison.json) | Agreement and 3×3 confusion counts from the 1,000 shared Sol/Luna judgments. Rows are Sol grades; columns are Luna grades. |
| [`depth-probe-scores.json`](depth-probe-scores.json) | Per-system scores from an earlier four-query pooling pilot. It is a distinct snapshot with provisional labels. |
| [`preprocessing-normalized.json`](preprocessing-normalized.json), [`preprocessing-lemmatized.json`](preprocessing-lemmatized.json) | Token, vocabulary, and empty-document counts for six processed fields across Arabic and English. |

To reconstruct a query's pool at depth 50 or 100, take the union of the first 50 or 100 IDs from its nine runs. Score only queries with a grade for every item in that union. Compute nDCG@10 with gains `2**grade - 1`, logarithmic discount, and the ideal top 10 drawn from that union. Precision and reciprocal rank treat grades 1 and 2 as relevant; `direct_mrr@10` uses grade 2 only. Pooled recall divides by the number of relevant items in that query's judged union. Average each metric across the complete queries.

Hadith IDs refer to the experiment's full-narration LK corpus snapshot, not IDs from the earlier bilingual matn build. The compact exports do not include corpus text or embeddings; they are sufficient to recompute the reported scores without rerunning retrieval or judging.
