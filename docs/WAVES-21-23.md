# Waves 21–23 · exact vector retrieval across queries

The [assessment](../experiments/batched-vectors/ASSESSMENT.md), [plan and decision criteria](../experiments/batched-vectors/ROADMAP.md), [accuracy study](../experiments/batched-vectors/ACCURACY.md) and [original reproduction guide](../experiments/batched-vectors/REPRODUCE.md) preserve the starting point on c7d6010. Those four lab builds predate production validation, budgets and mutable index handling.

## Frozen comparison plan

Measure an explicit batch against repeated owner-checked requests and also against independent groups of one using the same new engine. Keep existing API defaults and graph calibration unchanged. Use medians of **within-round** baseline time divided by candidate time, three fresh stores and processes per fixture, one warmup, eight rotated pairs per process and per strategy. Measure the complete group. Validation after retrieval compares every ID in order, every score field and all pre-limit counts with flat exhaustive search. Check packed exhaustive on all cases, refresh both projections after a replacement and compare to an exhaustive fresh rebuild. The separate [mathematical contract](CERTIFIED_COSINE.md) uses its own integer reference.

Freeze the following decision cells before running the production comparison.

- For 21A, require at least 1.5× for flat batches against the current flat policy on each of code8, code16, words8 and words16.
- For 21B, require at least 1.5× for one packed request against current bounded exact on code1 and single.
- For 22A, require at least 2× against the current bounded policy and 1.25× against the optimized one-query groups on each of the four 21A cells. The controls include both 512 and 2,048 pending targets under the same byte and row budgets.
- For 22B, use unseen GloVe rows 10,000–108,303 and the following eight queries (zero-based). The flat coordinate payload alone is 75 MiB. Record visible host cache size, interference limitations, real build, first use after reopen, warm group time, output encoding, refresh plus retrieval, fresh rebuild plus retrieval, and whole-process high-water RSS. No speed floor is imposed on the holdout. Include near duplicates, strict and inclusive cutoffs, identical vectors, disjoint and common allowlists, a scalar remainder, 128–1,536 dimensions and k through 100.
- For 23, require no decision discrepancies against independent integer arithmetic, with explicit ties, signs, cancellation, scale extremes, strict/inclusive cutoffs, zero budget, wide dimensions and dense duplicates. Report the cost and number of exact evaluations.
- The 5% control rule in the original plan applies before automatic switching of existing APIs. No such change is proposed. All adverse controls and any missed targets belong in the report.

The code inputs are 1,023 source fragment vectors and fixed test queries extracted at c7d6010. The independent language corpus uses the first 8,192 Stanford GloVe rows and the next 16 as queries. [Gensim's data catalog](https://github.com/piskvorky/gensim-data) lists the [Stanford Wikipedia 2014 and Gigaword 5 vectors](https://nlp.stanford.edu/projects/glove/) as glove-wiki-gigaword-100 under PDDL. The workflow downloads the checksum-pinned data archive only. It never imports dataset code. Neither the vocabulary nor the vectors are committed. The source and derived hashes are fixed in the [benchmark](../scripts/vector-bench).
