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

## Native results

The [measured revision](https://github.com/bubbis-poncho/veindb/commit/d1cc6e5ff35f17d436787306634a36b1ffc5e4a9) passed all native experiment gates on 31 December 2026 in Forgejo run 155. [Raw measurements](../evidence/wave-12-14/paired.jsonl) include the lock, source and binary digests. The qualification commit adds evidence, documentation and runs the validator's unit tests during normal CI. The measured graph sources and fixture are unchanged.

The release build used Blood 0.0.28 `de7e0ab5` with store vintage `b6a0044a`, Linux 7.0.0-31-generic x86-64, glibc 2.36, AMD Ryzen 9 5900X and 22 logical CPUs visible to the shared container. All workloads are synthetic. Expect variation on a shared host. Timings exclude loading fixtures and validating results. Paired speedups are medians of individual reference times divided by the corresponding candidate times. They can differ from the ratio of the two reported medians.

### A and C · Join counts

[Scalar SQL counts and watches](COUNT_JOIN.md) preserve duplicate multiplicity. For the two smaller cases, each input has 1,024 rows. Both executors ran once to warm up, then in alternating order for 12 pairs. The reference calls `select_until` with a callback that never cancels. It materializes matching pairs. The duplicate case allows 65,536 buffered rows for both executors. The large case uses the ordinary default SELECT budget with 10,000 rows on each side.

| Keys | Pairs | Reference median | Count median | Paired speedup | After moving one row on both sides |
|---|---:|---:|---:|---:|---:|
| 16 | 65,536 | 8.435 ms | 1.099 ms | 8.16× | 65,410 |
| 1,024 | 1,024 | 1.988 ms | 1.817 ms | 1.09× | 1,024 |
| 1 | 100,000,000 | Outside default buffer | 17.548 ms | — | 99,980,002 |

A separate single execution of the disk-backed executor returned the same first two counts in 43.285 s and 1.389 s respectively. It wrote 1,291,291 and 65,563 logical bytes. Its default match ceiling excludes the 100-million-pair case. Keep spill available when the **inputs** exceed memory.

### B · Grouped subscriptions

Each pair starts with 32 aligned readers per method on one database. The backlog contains batches of 500 unrelated documents followed by 16 commits of 16 products, with a different price threshold for each reader. Each reader consumes one complete page. The control polls readers separately. [Coordinated polling](WATCH.md#coordinated-grouped-polls) visits each revision once across the group. Complete delta vectors match, and each reader's totals and revision agree with an independent formula and the committed head.

| Documents | Revisions | Independent median | Together median | Three paired speedups | Median |
|---|---:|---:|---:|---|---:|
| 100,000 | 216 | 724.30 ms | 68.52 ms | 12.33×, 9.53×, 10.57× | 10.57× |
| 1,000,000 | 2,016 | 9,003.42 ms | 681.54 ms | 13.21×, 11.95×, 11.37× | 11.95× |

Each pair used a fresh store, alternating which method went first. Both backlogs exceed the 64-entry cache. Small pages that already fit in the cache can benefit less. A large coordinated page must hold pending updates for every reader.

### D and E · Graph trails and live state

One hub and 1,000 incoming edges produced **999,000 ordered trails** in one 0.314 ms count. Cascading one deletion left 999 × 998 = 997,002. The [trail counter](TRAIL_COUNTS.md) excludes reuse of the same stored edge, including when both arms match it. It supports a fixed two-edge shape. Other traversals retain their existing semantics.

The live measurements below are individual observations. Each seed matched the original result, and each poll matched a fresh query at the new revision. Logical state excludes allocator capacity, scratch buffers and shared journal state. The large join watch allows 20,010 retained rows across both inputs.

| Watch | Logical bytes | Seed | One poll |
|---|---:|---:|---:|
| Join, 16 keys | 44,118 | 1.241 ms | 20.07 µs |
| Join, unique keys | 70,398 | 1.138 ms | 34.72 µs |
| Join, one key | 420,021 | 12.406 ms | 65.06 µs |
| Trail count | 112,048 | 1.382 ms | 34.64 µs |

The [five client workflows](../bindings/WORKFLOWS.md) follow both totals through a branch merge. Counts report the absolute total at the delivered revision. Reseed after reopen or retention loss. Use the change feed to observe every intermediate transition.

### F · Packed exact retrieval

Each dataset has 4,096 vectors of dimension 384, seed 400009 and k = 5. The [fixture](../scripts/exact-fixture.blood) rotates three policies over 16 queries per dataset. Eight use all vectors and eight filter to 512 IDs. All 80 ordered results, scores and cosine values agreed with both exhaustive controls. Packed and flat projections reported 2,916,608 and 13,893,888 estimated bytes respectively.

Each time cell gives the median milliseconds for **packed exhaustive / bounded exact / flat exhaustive**, in that order. The reads columns count original records fetched by bounded search across the eight queries.

| Dataset | Full, ms | Reads of 32,768 | Filtered, ms | Reads of 4,096 |
|---|---:|---:|---:|---:|
| Uniform | 116.10 / 2.60 / 2.50 | 355 | 14.22 / 1.35 / 0.74 | 223 |
| Near | 119.83 / 2.68 / 2.45 | 303 | 15.39 / 1.73 / 0.72 | 263 |
| Overlap | 123.87 / 2.66 / 2.70 | 302 | 15.89 / 1.66 / 0.98 | 225 |
| Skew | 127.06 / 3.40 / 2.50 | 390 | 15.42 / 1.75 / 0.73 | 259 |
| Identical | 106.98 / 113.09 / 1.95 | 32,768 | 13.21 / 15.13 / 0.69 | 4,096 |

The four varying datasets required 2,320 of 147,456 full record reads, a 98.43% reduction. Every eligible packed code is still visited. Identical vectors forced a full read and the extra work cost time. Flat search was generally fastest when memory allowed it. Keep [bounded exact](PACKED_BOUNDS.md) opt-in for packed projections with expensive original reads. Its numerical argument assumes intact, matching data and the specified floating-point behavior. A skipped source can contain an undetected read error. The argument has no machine-checked proof.

**First use.** Thirty separate processes reopened the flushed stores, rebuilt one projection each and issued the first full or filtered query. All ten three-way comparisons matched. Across the four varying datasets, median elapsed time from open through the full query was 270.35 / 155.71 / 151.06 ms. For filtered queries it was 155.59 / 136.59 / 143.75 ms. These measurements include building each projection. They exclude process startup and leave the OS file cache intact. One observation per combination cannot establish a stable ranking for first use.

### G · Verification and reproduction

Forgejo candidate run 156 at `3004d61` passed 355 core tests and 25 example tests with no skips or refusals, type checking, lint, smoke tests, all five binding workflows, profile sizes, feature consumers and LLVM exclusions. It also checked selective work, capacity and descriptor limits. The minimal CI image ran the Python examples from the unpacked wheel. The benchmark validator passed 13 tests, including rejection of missing measurements, altered scores, unsafe tie pruning, wrong state and timing regressions.

The final reporting changes split filtered and unfiltered replay output and corrected the Python summary to include all eight tested watch modes. See the [CI history](https://github.com/bubbis-poncho/veindb/actions/workflows/ci.yml) for the checks on the merged revision.

Replay the published measurements from the repository root at this qualification revision.

```sh
sha256sum -c evidence/wave-12-14/SHA256SUMS
scripts/exact-bench-test
scripts/exact-bench evidence/wave-12-14/paired.jsonl
```

Replay checks the graph sources including tests, vector fixture generator, benchmark fixture and lock against the recorded digest. Use the qualification checkout when later changes invalidate the digest. The raw measurements preserve timings and first-query hits. Rerunning the native fixture also checks the in-process results before emitting measurements. Use the [exact analytics workflow](../.forgejo/workflows/exact.yml) on the intended revision for a fresh run. The workflow preserves the checksum and compressed JSONL in its log.

## Roadmap after qualification

Use representative workloads to decide where to enable these APIs by default. Check latency, memory, skew, query frequency, cold starts and the cost of retained watches. Broader shapes, automatic routing and durable recovery for new watch types need separate correctness and workload evidence. A future formal specification can describe equality, duplicate multiplicity and edge identity independently of the executor. The differential tests here give finite evidence.
