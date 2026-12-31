# Faster exact vector search for VeinDB

**Research decision · 31 December 2026 · [VeinDB c7d6010](https://github.com/bubbis-poncho/veindb/commit/c7d6010073e4307986e300bbff0bd5964b039714)**

**Build an explicit batch API, starting with full-precision flat search.** A caller that already has several queries can scan a stored vector once for four of them. On the 16-query code retrieval proxy this cut median time from 3.77 to 1.32 ms. For callers with a smaller index budget, the packed prototype cut 16.05 to 2.82 ms and 652 original record lookups to 66. Both preserve the current ordering and score contract in these tests. The packed projection used about 21% of the flat projection's estimated retained bytes. The fastest new path for this fixture was the straightforward four-query flat scan. Its time includes the benefit of doing some policy and validation work once for the group. We did not isolate the arithmetic alone on flat storage.

This is an isolated study in native Blood, with separate Python simulations and numerical checks. It has no production integration or release qualification. [The proposed roadmap](ROADMAP.md) includes rollout decisions and stop conditions. [The reproduction guide](REPRODUCE.md) links the raw measurements. Read [the accuracy investigation](ACCURACY.md) for a separate, more ambitious guarantee.

## What the sources support

**OpenAI.** I checked the [67-page PDF](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/paper.pdf), [manuscript statement](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/preprints/The-Exponential-Time-Hypothesis-is-False-October-25-2026/build/main_full_version.tex#L45-L75), [scope of formalization](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/docs/378.md), [Lean endpoint](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/OAI/Algorithms/SubexponentialSAT/SqrtLogSpace/Final.lean#L71-L85) and [comparator configuration](https://github.com/openai/math/blob/0364b3e06d1c3b91010358658966a9ae79491f15/lean/ComparatorChallenges/SubexponentialSAT.json). The PDF SHA-256 was `5b1612dc2eebb2cad5b4cbe62d1fed2982f01ab1908c26f70010a651487e8123`. This is the same work considered in earlier waves. Its result concerns fixed-width Boolean formula counting. The formalized time bound is weaker than the strongest manuscript statement. Neither specifies the cost of a vector scan. I see no engineering case for a solver here. The useful practice is to define an independent answer and test every shortcut against it. We did not rebuild the proof.

**Kamome.** [Deng and colleagues, v1, 27 December 2026](https://arxiv.org/abs/2612.43440v1), give a direct lead. [Sections 3.2 and 3.3](https://arxiv.org/html/2612.43440v1#S3.SS3) describe reusing blocks across queries, deriving an initial cutoff from candidates, screening with inexpensive bounds and fetching originals to verify survivors. Their [numerical theorem](https://arxiv.org/html/2612.43440v1#S3.SS5) assumes a fixed set of unique IDs, finite binary32 coordinates in 1–32,768 dimensions and specified binary64 rounding and underflow behavior. It certifies squared Euclidean ranking. VeinDB has different arithmetic, a qualification count, allowlists and mutable database revisions.

The [repository linked by the paper](https://github.com/dynos01/kamome) was empty when checked on 31 December. The web view, Git refs and file/commit requests yielded no implementation to inspect. Licensing and implementation details remain unverified. We inspected the authors' related [Errpedia verification code](https://github.com/dynos01/errpedia/blob/3f9e0416158868f60a6fb2e00a81f145034fc857/verify_ground_truth.py#L133-L158), which checks squared-distance top-10 membership. VeinDB additionally needs order, score fields and counts. All Blood variants here were written independently against VeinDB. There is no Kamome code dependency or claim to reproduce its engine.

The most relevant paper measurement is the [single-core ablation](https://arxiv.org/html/2612.43440v1#S5.SS3). With pruning, initial candidates and SIMD held fixed, block reuse improved verification 4.85–8.29× at B = 64 and k = 100, excluding ANN retrieval. The [38.51× result](https://arxiv.org/html/2612.43440v1#S5.SS2) is one DEEP100M comparison. Two single-query cases lost. The paper reports [25.78–33.33% extra storage](https://arxiv.org/html/2612.43440v1#S5.SS5), and in [one application](https://arxiv.org/html/2612.43440v1#S5.SS8) preparation pushed the crossover to between 32,768 and 49,152 queries. These are reasons to measure a simple approach that reuses the projections VeinDB already has.

## The opportunity in the existing code

[Wave 14](https://github.com/bubbis-poncho/veindb/blob/c7d6010/docs/WAVES-12-14.md#L61-L79) already avoided most original lookups on four varying synthetic workloads. The [packed representation](https://github.com/bubbis-poncho/veindb/blob/c7d6010/graph/search_bounds.blood#L12-L95) stores a per-row residual. Each query visits every eligible code, uses the residual to enclose the exhaustive cosine and, for survivors, [loads and normalizes the source](https://github.com/bubbis-poncho/veindb/blob/c7d6010/graph/search_policy.blood#L33-L48). Repeating the request repeats the coordinate conversions and often the same record decoding. Flat exact skips source gets but reads each full vector again per query. Even perfect pruning leaves the packed scan itself.

We separated three effects in [the final comparison implementation](paired/batch.blood).

1. **Reuse full-record decoding.** Visit a vector once across queries. If at least one query needs the original, read and normalize once, then score it independently for each such query. No lasting decoded vector cache is needed.
2. **Wait for a better cutoff.** For each query retain the k largest lower endpoints from distinct rows certain to qualify. The kth of these is a lower bound on the final kth score. A proven qualifier whose upper endpoint is strictly below this floor or the live verified kth score cannot win, but still contributes exactly once to the count. Equality must survive for ID ties. If membership itself is uncertain, verify the original even when rank is hopeless. At 512 pending pairs, finish the current vector, discard newly proven losers in order, and verify survivors if more than 384 remain. Recheck again before fetching. Up to 511 + B pairs are live. A limit on the number of entries still leaves byte usage to account for.
3. **Reuse the coordinate itself.** Maintain four independent sums, decode each packed coordinate once per four queries, and update those sums in the original coordinate order. The flat control reads each stored full-precision coordinate once per four queries. Remainders use scalar operations. This is portable Blood with no explicit intrinsics, ANN seeding, new sidecar or parallel workers. We did not measure hardware bandwidth or establish which compiler instructions account for the difference.

The [overlap model](MODEL.md) first reproduced all 80 historical source-read counts. On its mixed full/filter workload across four varying shapes, simple sharing reduced 2,320 modeled gets to 1,409. Using a stale block-start cutoff without rechecking **increased** gets to 2,651. The model's 256-row deferred list reached 596. These model counts use another query schedule and storage layout. Only the native experiments below measure time.

## What actually ran

The principal [ten-mode comparison](paired/results.txt) used Blood 0.0.28 (de7e0ab5, store b6a0044a), release mode, the pinned lock, an AMD Ryzen 7 7800X3D, Linux 6.8.0-155-generic, 16 logical CPUs visible on a shared host. For each of 19 cases we used two fresh processes and stores, opposite fixture order, one warmup per mode per process and ten measured rotations per process. All comparisons used in-process exhaustive flat answers. The independent packed exhaustive control also ran except for uniform B = 32. After every call, the driver checked every ordered ID, score, cosine, lexical value and complete pre-limit qualification count. No mismatch occurred.

All cells below are **median milliseconds per whole query group**, pooled across 20 warm observations per mode. B is query count. The stronger scalar is the better median of the two optimized single-query packed loops. Gets compare repeated shipped bounded search with the four-way packed scan. The [full observations](paired/native.jsonl) include index construction separately. [Paired ratios](paired/comparisons.md) use within-round divisions and can differ slightly from ratios of medians.

| Fixture | B | Current packed | Better scalar packed | Four-way packed | Current flat | Four-way flat | Gets |
|---|---:|---:|---:|---:|---:|---:|---:|
| Uniform | 1 | 2.29 | 1.17 | 1.17 | 0.92 | 0.93 | 58 → 7 |
| Uniform | 8 | 15.95 | 9.56 | 4.44 | 7.81 | 2.63 | 355 → 62 |
| Uniform | 32 | 61.62 | 38.02 | 17.50 | 29.91 | 10.60 | 1,339 → 228 |
| Near | 8 | 14.66 | 9.44 | 4.40 | 7.25 | 2.77 | 303 → 64 |
| Overlap | 8 | 14.62 | 9.39 | 4.39 | 7.22 | 2.63 | 302 → 60 |
| Skewed | 8 | 16.49 | 10.75 | 5.90 | 7.22 | 2.68 | 390 → 123 |
| Shared allowlist | 8 | 6.47 | 2.45 | 1.59 | 1.09 | 0.36 | 244 → 54 |
| Threshold near scores | 8 | 70.66 | 65.84 | 47.06 | 7.66 | 3.03 | 2,850 → 2,011 |
| k = 64 | 8 | 73.62 | 25.40 | 33.57 | 7.49 | 3.15 | 2,978 → 1,356 |
| Identical | 16 | 84.86 | 84.96 | 6.49 | 0.96 | 0.36 | 4,096 → 256 |
| Code terms | 1 | 0.90 | 0.37 | 0.37 | 0.23 | 0.23 | 35 → 6 |
| Code terms | 8 | 7.71 | 2.93 | 1.55 | 1.84 | 0.66 | 310 → 40 |
| Code terms | 16 | 16.05 | 5.93 | 2.82 | 3.77 | 1.32 | 652 → 66 |

The code fixture uses 1,023 actual VeinDB function fragments and deterministic queries from tests. The 384 coordinates are term weights. It is a proxy for retrieval over source, without learned embeddings or relevance labels. Most synthetic runs use 4,096 rows of dimension 384 and k = 5. Identical uses 256 rows. In the 4,096-row case index estimates were 2,916,608 bytes packed and 13,893,888 flat. In the code case estimates were 728,632 and 3,470,272 bytes. These figures exclude scratch and database storage. The runs keep both indexes resident. These working sets do not establish performance beyond cache.

## How the evidence changed the design

The [six-mode run](results.txt) exposed a misleading win. Delaying verification cut the code batch of 16 from 15.93 to 6.05 ms, yet independent delayed queries needed only 5.90 ms. At B = 32 on uniform vectors the delayed batch made 402 gets against 238 for the improved scalar path. The shared buffer filled before its cutoffs had matured.

[The second run](fused/results.txt) introduced compaction and four accumulators separately. In the ten-mode comparison on code B = 16 the progression was 652 gets in 16.05 ms originally, 218 in 8.17 ms sharing only, 109 in 6.11 ms delaying, 66 in 5.29 ms compacting, then **the same 66 in 2.82 ms** with four accumulators. Counting gets alone would miss the last gain. That packed variant outran the shipped flat search here. Giving flat the same four-query loop took it to 1.32 ms and reversed the ranking.

The remaining exceptions are informative. Repeated identical rows provide a 13× improvement against shipped packed retrieval solely as an extreme high-overlap workload. Flat remains far faster. Near a threshold, pre-limit counts compel many original checks. At k = 64 the 512-pair batch consumed 33.57 ms against 25.40 ms for improved single queries. It would be premature to route all requests to one batch or to expand a client's retained index automatically.

## Can we fix the high-k regression?

We reran six cases with two more controls. Each process rotated all twelve modes twelve times after warmup. One control splits the original request into consecutive groups of four, reusing the 512-pair allocation target sequentially. The other preserves all queries in one scan and raises the target to 2,048 pending pairs. All six cases used the exhaustive flat reference. The second exhaustive packed check ran on four cases, omitting uniform B = 32 and k = 64 at B = 16.

| Fixture | B | Better scalar packed | One batch, 512 | Groups of four, 512 | One batch, 2,048 | Gets at 512 → 2,048 |
|---|---:|---:|---:|---:|---:|---:|
| k = 64 | 8 | 25.06 ms | 32.73 ms | 25.69 ms | 18.49 ms | 1,356 → 705 |
| k = 64 | 16 | 50.16 ms | 54.88 ms | 54.45 ms | 45.47 ms | 2,189 → 1,785 |
| Threshold near scores | 8 | 65.68 ms | 46.73 ms | 54.01 ms | 46.34 ms | 2,011 → 1,989 |
| Identical | 16 | 83.69 ms | 6.50 ms | 21.86 ms | 6.49 ms | 256 → 256 |
| Code terms | 16 | 6.10 ms | 2.80 ms | 3.11 ms | 2.80 ms | 66 → 66 |
| Uniform | 32 | 37.93 ms | 17.14 ms | 17.35 ms | 17.15 ms | 228 → 228 |

[The sizing study](sizing/results.txt) shows that the larger buffer beat optimized scalar at k = 64, by 1.36× at B = 8 and 1.10× at B = 16. The peak live pair count recorded during warmup on the latter went from 520 to 2,052. The packed 2,048 target beat the compact scalar at both widths in every one of 24 paired rounds per width. The scalar loops never reached 512 there. At B = 16 the larger batch still fetched more records than the optimized scalar loop, but finished sooner. A 2,048-pair buffer buys little at k = 5 here. Splitting includes query cloning and can sacrifice record reuse. It increased gets from 256 to 1,024 on identical vectors, but reduced them from 1,356 to 1,038 at k = 64 and B = 8. **Budget pending pairs as a function of query count, k and the available bytes**, and keep a strong scalar path when capacity is tight. A universal tuning rule would require independent holdout data.

## Recommendation and limits

- Offer immediate, synchronous batch retrieval where a caller already has multiple queries. Good early consumers include offline recall audits, evaluation of retrieval changes and groups of code-search requests at the same revision. For a single interactive query, a better cutoff may help without any batching delay.
- Choose flat when the caller can afford it and needs throughput. Choose packed when the retained footprint matters, especially where there are few threshold ambiguities. Expose both the work saved and the maximum live scratch. Do not equate fewer database gets with fewer physical disk or DRAM reads.
- Preserve the existing exact contract. We confirmed three native examples where binary64 and mathematical cosine yield different decisions. A separate [numerical prototype](ACCURACY.md) passed 802 query comparisons against a separate exact reference. This is a feasibility result for ordered IDs and threshold counts. It supplies neither a native speed result nor a proof about rounded scores.
- The lab assumes valid static data, current ownership, a matching revision, a shared allowlist or no filter, zero graph beam, vector-only queries, B ≤ 32 and k ≤ 64. It takes one revision check per group, bypasses repeated policy and calibration setup and omits production budget, cancellation, failure-atomicity and refresh integration. Each scalar deferred call also clones its input query. Index construction, storage latency on a cold machine, multi-user behavior and a realistic corpus larger than cache remain to measure. The proposed [Stage G](ROADMAP.md) covers these gaps.

Across four studies, 114 fresh processes completed. The measured loops and warmups checked 101,448 per-query answers including repetitions. The counts describe repeated observations of a small number of fixtures. The package is for evaluation. Competitive claims would require direct comparisons against other engines on the same hardware and data.
