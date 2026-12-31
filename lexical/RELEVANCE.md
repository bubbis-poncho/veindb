# Synthetic relevance check

## Protocol fixed before the first evaluation

Use the 22 fictional notices and 12 task judgments in `judgments_tests.blood`. The two example adapters use separate documents. All judgments are binary and were authored for this test. Each task describes its intent, plain positive terms, explicit query and all relevant IDs. Three tasks specify a visible subset. Apply the same visible IDs before top-k in every comparison.

Evaluate four policies with `.Legacy` analysis and the same two BM25 fields. Compare any-word positive terms against the explicit query, once with equal field weights and once with a 2× title weight. Body weight is always 1. The primary comparison is equal-weight any-word versus equal-weight explicit intent. Use positions for phrases. Freeze all text, labels, eligibility lists, query syntax, field weights, cutoff and metrics before measuring. Do not select weights or rewrite the tasks in response to results.

Report mean nDCG@3 with binary gains and log-base-two discount, mean recall@3 and mean reciprocal rank@3. Each task has equal weight. Missing hits contribute zero. Normalize discounted gain by an ideal ranking of up to three relevant hits. Count the total irrelevant results returned in the top three across all tasks and verify that no ineligible or duplicate IDs are returned. Show the top three IDs for each query in the primary comparison so a reader can inspect both improvements and regressions.

These are deliberately small synthetic checks, independent of production data. The same author wrote the notices, queries and labels. They are held out from the implementation examples and from tuning. They do not measure production relevance, traffic, latency or statistical significance.

## Results

The explicit queries removed 12 irrelevant hits and returned the same number of relevant hits overall. They lost a relevant paraphrase in one task and gained a relevant hit in another. Macro recall and nDCG fell slightly. Doubling the title weight reduced the any-word scores and left the explicit rankings unchanged.

| Query | Title weight | nDCG@3 | Recall@3 | MRR@3 | Relevant returned | Irrelevant returned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Any | 1 | 0.8598 | 0.8472 | 0.9167 | 15 | 14 |
| Explicit | 1 | 0.8522 | 0.8333 | 0.9167 | 15 | 2 |
| Any | 2 | 0.8409 | 0.8472 | 0.8750 | 15 | 14 |
| Explicit | 2 | 0.8522 | 0.8333 | 0.9167 | 15 | 2 |

There were 18 relevant query–notice pairs. A search can return fewer than three results. The four policies produced no ineligible or duplicate IDs. Here are all equal-weight results in rank order.

| Plain query | Explicit query | Relevant IDs | Any top 3 | Explicit top 3 |
| --- | --- | --- | --- | --- |
| bike repair | `ALL bike repair` | 2 | 2, 4, 3 | 2, 4 |
| indoor plant | `ALL indoor plant` | 5, 6 | 5, 6, 7 | 5, 6, 7 |
| ceramics | `ceramics -kids` | 8 | 8, 9 | 8 |
| river walk | `"river walk"` | 11 | 11, 12, 13 | 11 |
| seed library | `"seed library"` | 14, 16 | 16, 14, 15 | 14 |
| wood carving | `"wood carving" -showcase` | 17 | 17, 18, 10 | 17 |
| outdoor first aid | `outdoor "first aid"` | 19 | 19, 20 | 19 |
| library seeds | `ALL library seeds` | 6, 14, 15 | 14, 16, 6 | 14, 6, 15 |
| sunset | `sunset` | 1, 21 | 21, 1 | 21, 1 |
| beginners | `beginners` | 10 | 10 | 10 |
| evening class | `ALL evening class` | 2, 17 | 17, 18, 8 | 17 |
| cycling maintenance | `ALL cycling maintenance` | 2 | 1 | none |

The exact phrase excludes the library orientation even though it describes the seed exchange. The conjunction for `library seeds` frees a slot for the seed-saving workshop. The former loses half of a task's relevant hits, while the latter gains one third. This explains the drop in mean recall despite equal totals. The power plant tour still matches both words of `indoor plant`. Neither strategy connects `cycling maintenance` to `Bike repair`.

With title weight 2, the any-word results for `seed library` begin with 14 and 16 in that order. For `evening class`, the showcase at 18 outranks the relevant class at 17. Other rankings remain unchanged.

## Reproduce

From the workspace root with Blood 0.0.28, run the [two adapter examples](DEMO.md) and the [measurement](relevance_tests.blood). The dev test prints four JSON objects in table order. Each `top` array follows the task order above. Assertions check the metrics to within 1e-9 and verify eligibility and uniqueness.

```sh
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test lexical/demo_tests.blood lexical/relevance_tests.blood --show-output
```

All policies run through the standalone lexical package with the legacy tokenizer. The any-word baseline uses the same weighted field scorer as the explicit queries. These results isolate query semantics and field weights within this implementation. They cannot establish a change in quality relative to a different engine or a previous release.
