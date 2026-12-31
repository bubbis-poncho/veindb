# Endpoint counts, live graphs and sparse projection builds

The [assessment](../experiments/graph-layout/ASSESSMENT.md) and [original experiments](../experiments/graph-layout/REPRODUCE.md) are frozen at [3a73bc8](https://github.com/bubbis-poncho/veindb/commit/3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a). They cover the OpenAI manuscript and Lean result, RadixGraph v2 and its implementation, 51 synthetic cases, 24 file pairs from repository history and a finite model of watch updates. Those results describe research prototypes. This roadmap requires separate evidence for the implementation users receive.

## What shipped on main

[Endpoint counts](PAIR.md) reuse ordered adjacency or a matching projection. [Live counts](TRAIL_COUNTS.md) track the common neighbors across journal revisions. [Dynamic walks](dynamic.md) can retain small edits and reuse visitation marks. [Projection builds](WALK-V2.md) can narrow sparse ID searches with an optional directory. The measurements below cover these database operations. The work uses the existing storage engine and requires no store migration.

## Delivery plan

| Stage | Scope | Acceptance |
|---|---|---|
| 15A | Count trails with two known endpoints. Choose a bounded intersection or point lookups. Allow reuse of a matching projection. | Match ordinary rows and the general scalar executor. Check both orientations, same-edge exclusion, kinds, filtering, limits, stale projections, cancellation and skew. Aim for ≥2× over the faster existing path on large and history cases. Reject more than 5% median loss on small controls. |
| 15B | Keep small per-source edits against compressed sparse rows. | Avoid a source reread after one edit on a 100,000-edge hub with 64 KiB of overlay space. Require ordered parity after every update, including retractions and deletion followed by reuse. Preserve the old view on failure. |
| 15C | Reuse dense visitation marks after changes and bound compaction by the update and read workload. | Exercise 1, 8 and 128 walks per refresh, sparse IDs, unrelated roots, new vertices, multi-hop order, broad churn, fallback and rebasing. Target ≥20% total improvement on the hot hub and ≤5% median regression on low-degree controls. |
| 16 | Maintain exact counts for the two named endpoints on committed revisions. | Seed the 4,096-file Imports pair under the default cap. Match independent results through simultaneous edits, coalescing, cascades, merges, failed pages and retention loss. |
| 17 | Narrow sparse destination lookups during projection construction. | Compare 8, 12 and 16 bits, hashing and binary search. Verify complete CSR equality. Require ≥15% median build-time gain on held-out sparse workloads before enabling automatic selection. Skip dense or concentrated layouts. Account for temporary storage. |
| G | Validate the combined revision against independent controls. | Preserve filesystem-only capabilities, dependency lock, format, logical work and error contracts. Run paired benchmarks, validator controls, all core and example tests, lint, type checking, smoke, capacity, descriptors, five clients, binary sizes, feature consumers and IR exclusions. Verify both main branches. |

Performance targets apply to the stated fixtures on the qualification host. No production service latency or write throughput follows from isolated traversal and build timings. If a target is missed, retain its measurements, investigate and repeat with the same controls. Broader automatic routing needs representative consumer traces.

## Measurements on the accepted engine

The [native receipt](../evidence/wave-15-17/paired.jsonl) records [df5214a](https://github.com/bubbis-poncho/veindb/commit/df5214a4a4585f8cf5ab07217e6f54ca5593e152) and the baseline [3a73bc8](https://github.com/bubbis-poncho/veindb/commit/3a73bc8edd08f0c5936cd62888ca8c1f5eaf6e9a). Both builds used blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a), release mode, the same lock, and new temporary stores. The job started collecting samples on 2026-12-31 at 18:11:18 UTC. The shared Linux runner reported AMD Ryzen 9 5900X 12-Core Processor and 22 visible logical CPUs. These short runs include scheduling noise. RSS is the child high-water mark including setup and launch overhead. Logical overlay numbers exclude the projection, allocator slack and decoded event.

### Counting trails

Times are median microseconds per prepared query. The comparison uses the faster median of the row and general scalar plans for each query. The projected column assumes the caller already owns a matching, current projection. Its construction time is recorded separately in the receipt. Each query ran once to warm up and eight measured times per plan per store, in rotating order across three stores.

| Case | General count | Rows | Endpoint count | Projected | Speedup over faster control |
|---|---:|---:|---:|---:|---:|
| small | 48.90 | 214.00 | 35.89 | 9.20 | 1.36× |
| large | 6,531.04 | 965.01 | 76.63 | 6.71 | 12.59× |
| fan | 6,516.12 | 16,038.58 | 77.36 | 7.48 | 84.23× |
| wide | 7,868.38 | 975.47 | 77.85 | 6.93 | 12.53× |
| reverse | 8,251.79 | 939,467.26 | 89.43 | 8.92 | 92.27× |
| both | 107.75 | 2,038.57 | 82.29 | 9.27 | 1.31× |
| same | 52.14 | 226.27 | 1.04 | 2.91 | 49.89× |
| imports | 2,261.17 | 115.03 | 31.35 | 3.49 | 3.67× |
| history | 128.81 | 98.48 | 18.31 | 2.97 | 5.13× |

The history row summarizes 24 individual file pairs from 262 files and 97 non-merge commits. The median of per-pair speedups uses the faster control for each pair. The new plan beat that control on 24 of 24 pairs. The sample deliberately spans zero, one and several co-changes. See [PAIR.md](PAIR.md) for admission, semantics and the limits of index-only reads.

In the Imports graph with 4,096 files and 12,288 edges, the [watch](TRAIL_COUNTS.md) used two retained rows and 48 logical bytes. Seeding examined nine inputs. An unlink and a relink were both committed before polling. The watch delivered counts of zero and one at their own revisions, charging two and four inputs respectively.

### Refresh and full walks

The following medians cover refresh plus the indicated number of full, one-hop walks. A cell shows old → new in microseconds. The gain uses the median of the three candidate/base time ratios. Each engine had four fresh stores with alternating order. Each 24-edit cycle mixed removals, insertions, property changes and retractions. The 3- and 32-neighbor controls repeated the cycle six times per store. The runner compared full and limited ordered results with live traversal after each revision.

| Degree | One walk | Eight walks | 128 walks | Gain | Peak staged bytes |
|---|---:|---:|---:|---:|---:|
| hub3 | 16.3 → 3.9 | 17.1 → 4.2 | 35.2 → 12.8 | 75.2% | 328 |
| hub32 | 20.1 → 4.8 | 25.2 → 16.4 | 118.0 → 42.3 | 64.2% | 178 |
| hub1024 | 106.7 → 12.1 | 204.4 → 57.9 | 1,822.4 → 853.3 | 71.7% | 2,305 |
| hub100k | 9,649.8 → 431.6 | 22,207.4 → 3,331.3 | 255,212.1 → 53,083.0 | 85.0% | 472 |
| sparse | 9,655.9 → 424.0 | 23,101.8 → 3,307.4 | 266,202.2 → 53,096.7 | 85.7% | 472 |

Neither 100,000-edge case reread an adjacency target during refresh. Both stayed within the 65,536-byte overlay budget. These are sample percentiles of refresh alone, using nearest ranks. The large cases have 96 observations each and the small cases have 576. Low sample counts limit conclusions about tail latency.

| Degree | Old p95 / p99 µs | New p95 / p99 µs | Peak RSS KiB |
|---|---:|---:|---:|
| hub3 | 23.3 / 30.2 | 5.8 / 8.8 | 3,020 → 3,188 |
| hub32 | 32.0 / 34.5 | 22.7 / 26.3 | 3,016 → 3,304 |
| hub1024 | 117.9 / 130.9 | 99.0 / 128.1 | 4,732 → 4,680 |
| hub100k | 7,969.8 / 8,385.4 | 12.9 / 17.8 | 26,212 → 23,076 |
| sparse | 8,473.5 / 12,601.3 | 14.4 / 24.1 | 26,560 → 22,796 |

### Projection construction

Median milliseconds per complete build, including strategy selection. Each of three stores ran one warm-up and twelve timed rounds per strategy in rotating order. All results matched the entire binary-search projection, including ID order, offsets, destinations and stride. The hash map exists only in the comparison executable.

| Layout | Auto | Binary | 8 bits | 12 bits | 16 bits | Hash | Auto gain vs binary |
|---|---:|---:|---:|---:|---:|---:|---:|
| dense | 8.62 | 8.61 | 8.62 | 8.61 | 8.61 | 10.85 | -0.1% |
| tenant | 12.66 | 12.66 | 12.15 | 12.18 | 12.21 | 10.89 | -0.1% |
| spaced | 8.99 | 13.12 | 10.53 | 9.01 | 9.00 | 10.36 | 31.5% |
| jitter | 10.22 | 15.73 | 12.81 | 10.32 | 10.09 | 12.35 | 35.0% |
| stripes | 10.27 | 13.29 | 11.25 | 10.23 | 10.29 | 34.98 | 22.7% |
| words | 9.26 | 12.54 | 10.38 | 9.27 | 8.84 | 10.19 | 26.2% |

The first five layouts each have 32,768 vertices and 98,304 edges. Jitter and stripes are additional sparse distributions outside the prototype study. Words has 36,541 vertices and 83,541 directed edges between successive file-scoped words on each line of the pinned Blood source. IDs come from eight bytes of a stable digest. The generator strips line comments, counts lexical adjacency and coalesces duplicates. It models a source index, with no claim about semantic references or a deployed customer's traffic. Automatic selection used no directory on dense or tenant layouts and 16,388 temporary bytes elsewhere. Timing differences between identical lookup strategies on control layouts reflect noise.

## How to verify

Use the repository root at the qualified revision. The offline checks need Python 3 and the recorded files. They verify the measurements, engine and benchmark inputs, sample counts, deterministic results, memory limits and acceptance thresholds.

```sh
sha256sum --check evidence/wave-15-17/SHA256SUMS
(cd experiments/graph-layout && sha256sum --check SHA256SUMS)
scripts/graph-bench-test
scripts/graph-bench evidence/wave-15-17/paired.jsonl
```

For a new run, the [qualification workflow](../.forgejo/workflows/graph.yml) fetches full history and the pinned compiler. It runs `scripts/graph-bench` in a clean checkout with the locked package available. The runner builds both versions from archives, adds the measurement commands to disposable pilot packages and injects an independent comparison builder into the candidate archive. The executable installed by the normal build contains no benchmark hash map. After the run, preserve the new `graph.jsonl` and checksum separately. Replay older receipts against their own revisions because the validator fingerprints the engine, tests and fixture generators.

The [first comparison](../evidence/wave-15-17/initial.jsonl) at [d8d1c22](https://github.com/bubbis-poncho/veindb/commit/d8d1c22eaaf2a887732feb6bdd58b246edcdb49c) missed the 5% regression limit on the two nontrivial arms. The direct plan took 121.23 µs, versus 114.35 µs for the scan. After both 65-ID samples fill, the executor now reads up to 256 IDs per arm within the same caller limits. This cuts the fixture from six range scans to four. The small-row refresh also gained a single-source journal path with a packed fallback. The repeat added the word graph and untimed full-rebuild checks.

Stage G also uses the [ordinary CI workflow](../.forgejo/workflows/ci.yml). It checks core and example tests, types, lint, smoke, the standalone lexical package, bounded work and capacity, descriptor use, C, C++, Python, Go and Rust bindings, example builds, binary sizes, feature consumers and LLVM API exclusions. The shared client fixture binds two author IDs and advances the same trail count through a merge. Graph capabilities, the dependency lock, ABI exports and persisted encodings stay unchanged.

## Measurement audit

The [second run](../evidence/wave-15-17/timing.jsonl) at [5c72c89](https://github.com/bubbis-poncho/veindb/commit/5c72c89d0c965569b3c51807d738421552d69a0f) passed the timing and correctness thresholds, including a 1.26× speedup on the previously failing case. Its 85 RSS values all equaled 48,864 KiB. Launching directly from Python allowed the parent process's allocated memory at fork to dominate every child measurement. Disregard RSS from that run. The [native launcher](../scripts/graph-rss.c) now forks from a small process, reports the benchmark child's Linux high-water mark with `wait4` and propagates failure. The validator rejects constant memory readings across the entire matrix. The SHA-256 digests of both benchmark executables match across the two runs.

## Follow-up work

Profile real consumer traces before expanding automatic selection to additional layouts, query shapes or write policies. Track degree skew, update density, the number of walks between edits and the cost of rebuilding a projection. For integrity checks, use `db.verify()` or [scrubbing](SCRUB.md). The endpoint shortcut can ignore damaged property payloads because it reads edge keys. Cancellation-aware scalar queries retain the general scan.
