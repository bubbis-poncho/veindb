# Synthetic relevance check

## Protocol fixed before the first evaluation

Use the 22 fictional notices and 12 task judgments in `judgments_tests.blood`. The two example adapters use separate documents. All judgments are binary and were authored for this test. Each task describes its intent, plain positive terms, explicit query and all relevant IDs. Three tasks specify a visible subset. Apply the same visible IDs before top-k in every comparison.

Evaluate four policies with `.Legacy` analysis and the same two BM25 fields. Compare any-word positive terms against the explicit query, once with equal field weights and once with a 2× title weight. Body weight is always 1. The primary comparison is equal-weight any-word versus equal-weight explicit intent. Use positions for phrases. Freeze all text, labels, eligibility lists, query syntax, field weights, cutoff and metrics before measuring. Do not select weights or rewrite the tasks in response to results.

Report mean nDCG@3 with binary gains and log-base-two discount, mean recall@3 and mean reciprocal rank@3. Each task has equal weight. Missing hits contribute zero. Normalize discounted gain by an ideal ranking of up to three relevant hits. Count the total irrelevant results returned in the top three across all tasks and verify that no ineligible or duplicate IDs are returned. Show the top three IDs for each query in the primary comparison so a reader can inspect both improvements and regressions.

These are deliberately small synthetic checks, independent of production data. The same author wrote the notices, queries and labels. They are held out from the implementation examples and from tuning. They do not measure production relevance, traffic, latency or statistical significance.
