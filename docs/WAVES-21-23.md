# Waves 21–23 · exact vector retrieval across queries

The [assessment](../experiments/batched-vectors/ASSESSMENT.md), [plan and decision criteria](../experiments/batched-vectors/ROADMAP.md), [accuracy study](../experiments/batched-vectors/ACCURACY.md) and [original reproduction guide](../experiments/batched-vectors/REPRODUCE.md) preserve the starting point on c7d6010. Those four lab builds predate production validation, budgets and mutable index handling.

## Delivery and decision

For a client with several vectors ready, use [search_batch](SEARCH_BATCH.md). Choose flat storage for throughput when it fits. Packed batches use less index memory and amortize access to originals. For an exact mathematical tie or a sensitive cutoff, use [certified_cosine](CERTIFIED_COSINE.md). It returns IDs and a qualification count, reading every eligible source. These additions are opt-in native Blood APIs. They introduce no waiting for other queries and no automatic rerouting of existing calls.

Poncho run 183 on [a606e1f](https://github.com/bubbis-poncho/veindb/commit/a606e1f6ceeace398786d45d64fd08585e4c5320) passed every frozen speed and correctness check on 31 December 2026. The [full results](../evidence/wave-21-23/RESULTS.md) include all 17 workloads, stage times, logical memory, RSS and arithmetic costs. The shared Linux runner used an AMD Ryzen 9 5900X with 22 logical CPUs visible, Blood 0.0.28 de7e0ab5 and locked kv. Times below are median **milliseconds per warm group**. Ratios are paired medians, which can differ slightly from the ratios of the displayed times.

| Input | Flat → batch | Bounded packed → batch | Packed vs improved scalar | Original gets |
|---|---:|---:|---:|---:|
| 1,023 code fragments, B = 8 | 2.037 → 0.731 (2.78×) | 8.002 → 1.588 (5.05×) | 1.94× | 310 → 40 |
| 1,023 code fragments, B = 16 | 4.083 → 1.453 (2.81×) | 17.101 → 2.960 (5.78×) | 2.13× | 652 → 66 |
| 8,192 word vectors, B = 8 | 3.948 → 1.730 (2.28×) | 7.567 → 2.437 (3.11×) | 2.30× | 412 → 52 |
| 8,192 word vectors, B = 16 | 7.892 → 3.418 (2.31×) | 15.328 → 4.774 (3.21×) | 2.33× | 867 → 103 |
| 98,304 held-out word vectors, B = 8 | 53.725 → 20.778 (2.58×) | 65.500 → 26.152 (2.52×) | 2.43× | 1,173 → 108 |

- **21A.** The four named flat comparisons all exceeded 1.5×. The same setup with one-query groups as controls also favored batching by 2.62–2.87×. Each lane retains the existing coordinate order. Widths 1 through 32 include scalar remainders.
- **21B.** One-query packed groups exceeded the 1.5× target on both selective cases. Original lookups fell from 35 to 6 on code and 58 to 7 on the uniform control. For one flat query the batch wrapper cost roughly 2–3% extra.
- **22A.** The four named packed comparisons exceeded both targets. At k = 64, the larger buffer reduced the median from 36.130 to 20.001 ms. At k = 100 it reduced 45.904 to 40.664 ms. Disjoint allowlists did essentially as well as independent optimized queries. Near a zero threshold, 647 ambiguous pairs still required exact scoring. The fastest packed ratio, 13.28× on identical rows, is a stress case. Flat won on absolute time there.
- **22B.** The 75 MiB held-out flat coordinate payload exceeded the 32 MiB L3 reported for CPU 0. Packed and flat index estimates were 42,074,368 and 110,100,736 bytes. Peak whole-process RSS reached 171,648 KiB with multiple projections. Median estimated first delivery including ingestion took 2.50 s flat and 2.54 s packed. After a replacement, refreshing and searching took 22.79 and 27.85 ms respectively, versus 605.48 ms for an exhaustive fresh flat rebuild and query. Flat ran first. OS caches stayed warm. There are no hardware bandwidth measurements.
- **23.** The exact evaluator agreed on 5,466 answers across 42,516 exact candidate evaluations in the second run. Those totals include repetition across processes and storage variants. The independent suite has 902 base queries. Every eligible candidate uses the exact path. Median time on ordinary 48-row cases was about 201 µs flat and 204 µs packed, rising to 2.64 and 2.44 ms for 1,024 tied rows. The [implementation argument](CERTIFIED_COSINE.md) describes the bounded integer arithmetic and the limit of 65,536 coordinates.

Both independent production runs returned the same reference IDs, scores, qualification counts, work counters and logical reservations for all 51 matched trials. All mathematical decisions agreed across the two runs. Keep single-query and approximate policies unchanged. The feature set does not include a new SQL grammar, a bindings extension, a disk migration or a versioned release.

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

## Running a retrieval evaluation

The [pilot](../pilot/vector_batch.blood) creates a disposable store, checks eight paths, returns the ordered flat reference hits for every query and tests refresh. A full query with no filter scores each indexed record on the standalone packed exhaustive control. Plan for that cost. Use the same pinned compiler and locked dependency as the rest of VeinDB.

```sh
blood pkg fetch &&
blood --frozen build pilot.main --release -o ./vein-pilot
work=$(mktemp -d)
./vein-pilot vector-batch "{\"path\":\"$work/db\",\"file\":\"\",\"shape\":\"uniform\",\"n\":1024,\"dims\":128,\"width\":8,\"k\":5,\"seed\":400009,\"rotation\":0}" > "$work/result.json"
```

Use a new store path each time. For a trusted input file, supply its path in `file` and set `shape` to `external`. Supply exactly n corpus vectors followed by width query vectors as row-major big-endian finite binary64 values, without a header. IDs run from 1 through n. Every vector needs a nonzero norm. Keep n between 1 and 250,000, dimensions between 1 and 1,536, n times dimensions at most 32 million, width between 1 and 32, k between 1 and 100, seed up to 100 million and rotation between 0 and 7. The driver reads the complete file into memory. Run this research workload only on inputs sized for the machine. The library APIs use their own documented limits.

`truth` contains the reference answers before the update. Each row has eight elapsed nanosecond samples for the complete group. Modes 0–7 are repeated bounded packed, repeated one-query packed groups, packed batch, repeated flat exact, flat batch, repeated one-query flat groups, packed with 512 and packed with 2,048. The two one-query controls get preconstructed inputs. The maintained groups include per-query validation. Build, first group, source ingestion, opening a flushed store, encoding the hit lists, exhaustive packed comparison and post-edit refresh or rebuild with retrieval have separate timers. The refresh comparison replaces vertex 1 with the first query. Both indexes share one process and store. OS caches remain intact. Summing a different subset of stage timers or comparing cold and warm columns changes the question being measured.

## Stage G and replay

Private Poncho run 180 passed all 17 new tests, type checking and lint. During development, the compiler first refused a private heap method call, the independent driver passed bytes where the decoder expected a string and four new tests required explicit type annotations. Runs 177–179 preserve those failures. The implementation uses the existing heap erase and insert helpers, reads the oracle file as text and fixes all four test types. No comparisons were removed.

At [6554ea5](https://github.com/bubbis-poncho/veindb/commit/6554ea5ea2b5e8dc9c5a6f8aaea695436be7c8f2), run 181 passed the full workflow. It executed 411 workspace tests including the examples, plus 25 tests in a separate lexical-only workspace. There were no refusals or skips. Type checking, zero lint findings, release pilot smoke, capacity, selectivity, descriptor checks, the C, C++, Python, Go and Rust binding suites, release examples, feature consumers and all nine LLVM inspections passed. The minimal consumer excluded 199 optional APIs. Even the ordinary vector consumer excludes the six new entry points. The minimal, standard and full profiles used 1,667,224, 1,861,144 and 2,336,712 bytes. These measurements used the pinned 0.0.28 compiler on the shared Linux x86-64 runner. Package capabilities, locked kv, storage format, bindings and C ABI are unchanged.

Run 182 on the same revision passed all frozen performance thresholds. The [first observations](../evidence/wave-21-23/initial/) preserve that run. On 16 code queries it measured 5.75× for packed batches over repeated bounded calls, 2.14× over the improved packed scalar and 2.81× for flat batches over repeated flat calls. On 16 GloVe queries the corresponding ratios were 3.21×, 2.33× and 2.30×. Both code and language workloads are single-process point-in-time evaluations. One measures retrieval of source term vectors, the other static word embeddings. Neither evaluates model quality.

Review identified a missing validation rule. A plausible winner list must have at least one source lookup per distinct winner and one full packed score per returned hit. The strengthened validator also requires unresolved work when a deferred candidate is scored and disallows sharing for disjoint lists. All 51 first-run observations passed the added read checks. The measurement harness then gained four more adverse controls, external wall-clock measurement and a report generator. These changes left the Blood engine, pilot and speed thresholds untouched.

The [raw receipts](../evidence/wave-21-23/) contain every timed mode and the pre-edit flat answers. Full result parity and refresh assertions run inside the pilot. Offline replay validates the observations, recalculates the speed gates and independently recomputes mathematical cosine decisions. For the latter, [the fixture](../scripts/certified-fixture.blood) verifies the decoded coordinate bits before measuring. The arithmetic comparison was reviewed separately against the signed-ratio argument and the integer oracle. This is a reviewed numerical argument with executable differential checks, without a machine-checked proof.

Use Python 3.11 or later at the repository root. The following replay commands use no network or Blood compiler.

```sh
(cd evidence/wave-21-23 && sha256sum -c SHA256SUMS)
python3 -B experiments/batched-vectors/verify.py
work=$(mktemp -d)
scripts/vector-report > "$work/summary.md" &&
cmp "$work/summary.md" evidence/wave-21-23/RESULTS.md
```

The first receipts have a different harness digest. Use their exact revision and an absolute evidence path for those.

```sh
base="$PWD/evidence/wave-21-23/initial"
work=$(mktemp -d)
git archive 6554ea5ea2b5e8dc9c5a6f8aaea695436be7c8f2 | tar -xf - -C "$work"
(cd "$work" && scripts/vector-bench --replay "$base/vectors.jsonl" &&
  scripts/certified-check --replay "$base/certified.jsonl")
```

Fresh measurements use the [large-runner workflow](../.forgejo/workflows/vectors.yml) on an authorized clean, full checkout. The vector runner verifies the compressed archive against its SHA-256, reads only numeric coordinates, hashes the derived inputs and keeps original index and result data in temporary directories. The arithmetic runner compiles an isolated pilot overlay from the measured commit. Both save raw JSONL in the run log for independent retrieval. Keep the two checksums and commit IDs with each comparison.
