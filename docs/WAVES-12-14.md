# Exact counts, journal sharing and packed vector search

The [assessment, raw observations and client experiments](../experiments/exact-counts/README.md) use the 0.5.0 release. They motivate these changes. They measure neither the native implementations nor a SAT solver. The research question is which summaries of stored data suffice for exact answers at a particular revision.

## Plan and gates

| Stage | Native change | Acceptance |
|---|---|---|
| A · 12A | Compute global COUNT(*) on a single equality join from key frequencies | Preserve duplicate and NULL semantics, filters, historical reads, statistics, limits and per-pair cancellation on the interruptible path. Count 100 million pairs with default buffers. On paired completed queries target ≥2× for duplicates and ≤5% regression for unique inputs. |
| B · 12B | Poll aligned grouped subscriptions together | Decode each revision once across the cohort, including a backlog larger than the cache. Validate budgets, errors, owner, retention and final sums before publishing any cursor. Compare complete deltas against independent polls. |
| C · 12C | Maintain global counts with duplicates on both sides | Compare seeds and edits to fresh queries, including simultaneous changes, key types, retractions, failure and retry. Account for retained state. |
| D · 12D | Count fixed two-edge trails through a common hub | Compare against explicit MATCH rows, exclude repeated use of one stored edge, exercise unequal filters and multiple hubs. Verify 999,000 ordered trails for one hub of degree 1,000. |
| E · 13 | Maintain the trail count through journal changes | Check links, unlinks, endpoint changes, deletions, coalescing, owner and retention. Preserve state on errors. |
| F · 14 | Bound packed vector scores conservatively in an opt-in search | Supply a numerical argument. Compare full ordered scores, ties and threshold counts with exhaustive search including filters, updates, adversarial cases and reopen. Keep an independent oracle. Measure original reads and elapsed time against packed exhaustive and flat search. |
| G · integration | Reproducible qualification and review | Run focused differential tests and paired native experiments, verify telemetry and negative controls, then pass the repository CI suites including five language clients, size, examples and modularity on the merge revision. Record any unmet goals. |

Keep the graph package filesystem-only and the locked KV and store format unchanged. Ordinary consumers should pay only for reachable features. Publication of a new version, release packages and a new storage format are separate decisions.

## Roadmap after qualification

Use representative workloads to decide where to enable these APIs by default. Check latency, memory, skew, query frequency, cold starts and the cost of retained watches. Broader shapes, automatic routing and durable recovery for new watch types need separate correctness and workload evidence. A future formal specification can describe equality, duplicate multiplicity and edge identity independently of the executor. The differential tests here give finite evidence.
