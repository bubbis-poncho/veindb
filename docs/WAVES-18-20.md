# Waves 18–20 · choosing a plan from the data

The [assessment and original acceptance criteria](../experiments/instance-sensitive/ASSESSMENT.md)
and [reproduction guide](../experiments/instance-sensitive/REPRODUCE.md) preserve
the research on c50be2e. Those prototype numbers apply to that revision only.
The study covers both papers, their implementation status, prior art, counterexamples
and why the projected four-cycle is the useful database experiment.

## Delivery plan

| Wave | Change | Evidence required to promote |
|---|---|---|
| 18A | Answer eligible shared-neighbor ID queries directly in MATCH. | Ordered differential tests, direction, labels, loops, misses and budgets. At least 2× median speedup on history and at most 5% median time loss on controls. |
| 18B | Count joined rows per left group using typed right frequencies. | Match the ordinary executor and a streaming aggregate. Check live and historical images, order, nulls and overflow. Answer the 100M join under default limits and reach 2× on history against the ordinary executor. |
| 19A | Try both index and point lookup execution for four hops behind a native opt-in. | Compare complete ordered trails to traversal and two fixed strategies. Account for all live payloads and cancellation. Target 2× against the last-hop check on independent consumers and at most 5% tiny-control loss against traversal. |
| 19B | Expose the physical plan, actual work, keys, witnesses, peak logical bytes and fallback reason to native developers. | Check changing inputs and a second codebase. Use observations for cost decisions only. |
| 20 | Add an explicit native projected four-cycle with set semantics. | Compare five strategies, automatic choice and spill against ordered SQLite DISTINCT. Include index building, hash, sort, deduplication, disk, skew and sparse inputs. |
| G | Integrate and decide which paths can ship by default. | Paired release builds on Poncho, replayable raw evidence, review, five bindings, examples, cancellation, typed failures, resource and binary-size checks, LLVM exclusions, unchanged storage, capability set, lock and C ABI. |

Work proceeds in parallel on MATCH, SQL and the explicit cycle API. Unmet speed
targets keep experimental paths opt-in. Any wrong answer, budget violation or
unexplained integration failure blocks promotion. The cycle API has a separate
set-valued contract. General query decomposition, new grammar and incremental
four-hop subscriptions remain outside this roadmap.

## What ships on main

The existing [shared-neighbor MATCH](PAIR.md#listing-shared-neighbors) and
[left-group count](GROUP_COUNTS.md) statements select the new operators
when eligible. C, C++, Python, Go and Rust all run both shapes through their
existing query APIs. The four-hop [bridge operator](BRIDGE.md) and
[distinct cycle query](CYCLE.md) are explicit Blood APIs. See
[plan observations](QUERY_OBSERVATIONS.md) for what each counter measures.
The general MATCH executor continues to handle ordinary four-hop requests.
The implementation covers fixed shapes. The Tornado complexity theorem
does not apply to these operators.

## Qualification measurements

The [accepted measurements](../evidence/wave-18-20/paired.jsonl) cover
[e926780](https://github.com/bubbis-poncho/veindb/commit/e92678065ac2f235a9e7cc8bedfa3be38d49c294).
Sampling started at 18:51:46 UTC on 31 December 2026 on shared Linux hardware,
AMD Ryzen 9 5900X 12-Core Processor with 22 visible logical CPUs.
The release archive used blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a), the checked-in
lock and fresh stores. The benchmark links reference controls only into
the temporary archive. Each comparison uses the same engine build.
The source for the history fixtures is pinned separately.

Each of 27 workloads ran in three processes. The middle pass reversed the
workload order. Query timings exclude data loading and include execution
and result construction. Row and SQL checks warm every eligible plan
before rotating their order. Per-query times are medians of pooled trials.
Speedups over groups of queries are medians of paired ratios.
The largest process high-water mark was 22,624 KiB,
including startup and loading. This is separate from logical payload limits.
Short measurements are sensitive to runner load.

### 18A · shared neighbors

On the frozen set of 24 pairs from 262 files and 97 commits,
the new plan won on all 24.
Median speedup was **5.63×**.
Each control had to take at most 105% of the traversal time.
These times are microseconds across 36 measurements per plan per query.

| Control | Traversal | PairRows | Speedup |
|---|---:|---:|---:|
| small | 213.76 | 36.18 | 5.91× |
| both | 2,125.72 | 83.34 | 25.51× |
| same | 262.95 | 1.03 | 254.06× |
| imports | 140.20 | 37.84 | 3.70× |
| large | 1,117.70 | 91.91 | 12.16× |
| wide | 935.20 | 76.37 | 12.25× |
| reverse | 41,444.32 | 66.85 | 619.95× |
| fan | 8,911.30 | 82.85 | 107.56× |

### 18B · grouped joins

The history fixture joins 173 test-file incidences to 476 source-file
incidences on commit and groups by the test directory. Frequency weighting
was **3.08×** as fast as pair materialization
and **1.04×** as fast as following right-side
chains without copying pairs. Avoiding pair construction accounts for most
of the improvement. The table shows microseconds across 27 timed calls
per measured plan. Empty and unique keys help expose additional overhead.

| Case | Pairs | Ordinary | Stream | Frequency |
|---|---:|---:|---:|---:|
| real | 6,935 | 1,396.01 | 471.93 | 453.84 |
| empty | 0 | 3,289.38 | 3,302.37 | 3,292.20 |
| unique | 2,048 | 3,601.88 | 3,386.91 | 3,359.25 |
| skew | 67,328 | 12,838.62 | 3,467.89 | 3,389.06 |
| repeat | 65,536 | 9,959.27 | 1,794.61 | 1,716.25 |
| null | 55,296 | 8,135.49 | 1,280.43 | 1,213.61 |
| light | 4,096 | 3,807.62 | 3,324.91 | 3,314.11 |

The 10,000 by 10,000 same-key query returned ten groups of ten million
under default limits. Median elapsed time was 18.12 ms with
40,000 examinations and 1,630,843 logical bytes.
The ordinary executor returned `TooLarge`. The streaming reference was
excluded from this stress case. A scalar count and all ten group values
were checked independently.

### 19A and 19B · four hops and the cost of choosing

The second history has 281 files, 121 commits and 649 incidences.
The 64 held-out pairs exclude the original named pairs. Both histories
share commits. An independent input uses 30 top-level source files from
the locked Blood kv package, with 1,357 file-to-identifier links and 16
ordered pairs chosen by hashing file names. See the [generator](../scripts/instance-kv).
The question is which other file connects two files via two different
identifiers. The fixed plans either check membership at the last hop
or build the entire right index. Times are microseconds.

| Input | Traversal | Last hop | Right index | Adaptive | vs last hop | vs index |
|---|---:|---:|---:|---:|---:|---:|
| history | 7,625.84 | 2,609.93 | 125.83 | 126.85 | 18.37× | 1.03× |
| holdout | 7,274.80 | 1,295.44 | 128.35 | 96.40 | 9.19× | 1.05× |
| kv | 261,303.47 | 6,920.56 | 1,806.30 | 1,736.63 | 3.87× | 1.03× |
| 69 → 144 | 31.02 | 48.59 | 164.18 | 30.71 | 1.58× | 5.35× |
| 144 → 69 | 20,768.52 | 4,966.51 | 165.48 | 175.71 | 28.27× | 0.94× |

The last two rows isolate the same files in opposite orders and are
excluded from the first row. The largest gains come from avoiding repeated
expansion. Relative to the full right index the median gain was just
3–5%, with individual losses. Keep the four-hop API opt-in.

On the tiny 69 → 144 case the adaptive plan took
99.0% of the traversal time, against a 105% ceiling.
Each four-hop plan ran 12 timed calls per pair, increased to 144 for
queries with at most 16 traversal examinations. The [changing graph
test](../graph/observation_tests.blood) uses one prepared query across
ten committed states and checks ordered equality as the plan changes.
The [fixed controls](../experiments/instance-sensitive/rows.blood) assume
fixture-specific maximum degrees. The production plan pages its inputs.

### 20 · projected cycle

SQLite independently joined the four relations and sorted the distinct
source/test pairs. The runner compared every emitted pair in order for
all seven modes across all eight workloads and three fresh stores each.
The six in-memory choices rotate start order across the three trials.
Each call builds its own indexes. Disk follows them using existing storage
indexes, a fresh scratch store and cleanup. Times below include the
callback checking the result against SQLite's precomputed answer.
All columns after the choice are median microseconds.

| Input | Pairs | Choice | Auto | Expand | Intersect | Group | Probe B | Probe D | Spill |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| all directory | 4,385 | group | 688.5 | 735.8 | 1,410.9 | 700.8 | 965.1 | 780.6 | 165,925.4 |
| all word | 251 | probe D | 261.7 | 359.7 | 604.2 | 357.8 | 460.1 | 261.9 | 144,884.2 |
| all basename | 75 | probe D | 350.6 | 474.0 | 675.5 | 356.2 | 639.2 | 299.4 | 125,872.4 |
| recent directory | 10 | probe B | 65.6 | 57.7 | 61.9 | 64.3 | 57.1 | 58.9 | 9,763.2 |
| recent word | 8 | probe B | 69.8 | 73.3 | 74.0 | 68.3 | 60.3 | 64.6 | 9,712.6 |
| recent basename | 3 | probe D | 62.5 | 72.1 | 74.5 | 75.9 | 65.6 | 66.1 | 10,287.2 |
| skew | 206 | group | 105.7 | 124.5 | 172.5 | 96.8 | 113.7 | 93.2 | 31,296.6 |
| miss | 0 | probe D | 97.5 | 118.5 | 144.5 | 97.8 | 133.8 | 87.4 | 27,703.7 |

The recent window covers the first 24 commits in topological log order.
Directory and basename have identical relation sizes, yet different
degree distributions favor different strategies. The automatic rule
uses degrees. It can lose to a fixed strategy on small inputs.

For the full directory case, the automatic plan spent a median
210.8 µs building indexes.
Peak logical payload was 140,320 bytes, including up to
88,728 bytes of hash entries and 70,160 bytes
of deduplication payload. The sort vector used 70,160 bytes.
These counters overlap. Spill used 3,024 logical page bytes
and wrote 78,930 logical bytes to scratch.
It remains a space tradeoff. The source database retains stable writes.

The [first paired run](../evidence/wave-18-20/initial.jsonl) passed the
original gates at [0f9940b](https://github.com/bubbis-poncho/veindb/commit/0f9940b9e2817902c8994d729e7c64e549a4df0e).
It spent 1,989.1 ms on this spill case. Only disposable scratch switched
to asynchronous writes with a flush before delivery. The accepted run
took 165.93 ms. These are separate runs with additional
changes and different runner load, so the difference cannot isolate a
single cause.

## Stage G and replay

The candidate must pass the [integration workflow](../.forgejo/workflows/ci.yml)
on the exact publication revision and the [benchmark workflow](../.forgejo/workflows/instance.yml)
on identical engine, client, fixture and runner sources. Only documentation
and evidence may change after the accepted measurement. Compiler diagnostics,
including module-private methods and lint on degree arithmetic, were corrected
before qualification. Independent review identified an empty typed column
alias that can cause an implicit sort. Both graph operators check the
resolved ordering. The regression test compares sorted output with traversal.
The SQL retry test deliberately runs out of space after staging the first group.

The measured engine passed all 394 workspace tests, all 25 lexical tests,
type checking and lint. The minimal LLVM consumer excluded 193 optional
APIs. The core gate includes the new [row](../graph/pair_rows_tests.blood),
[group](../graph/relational_group_tests.blood), [bridge](../graph/bridge_tests.blood),
[observation](../graph/observation_tests.blood) and [cycle](../graph/cycle_tests.blood)
suites. Additional checks cover capacity, descriptors, selective work, five
client workflows, examples, profile sizes and LLVM exclusions. Source storage,
the filesystem-only package, dependency lock and C ABI are unchanged.

Run the following checks from the repository root with Python 3.11 or later
and SQLite. Replay requires neither a compiler nor Git history. It checks
the engine and harness digest, regenerates the SQLite answers, verifies
the complete schedule, validates reported counts, workloads and resource
counters, and reevaluates each timing threshold. Native execution performed
the row-by-row comparisons. The receipts omit the full returned vectors.

```sh
sha256sum --check evidence/wave-18-20/SHA256SUMS
(cd experiments/instance-sensitive && sha256sum --check SHA256SUMS)
scripts/instance-bench-test
scripts/instance-bench evidence/wave-18-20/paired.jsonl
```

For the first run, extract its exact revision and supply the original
receipt by absolute path.

```sh
root="$PWD"
tmp=$(mktemp -d)
git archive 0f9940b9e2817902c8994d729e7c64e549a4df0e | tar -xf - -C "$tmp"
(cd "$tmp" && scripts/instance-bench "$root/evidence/wave-18-20/initial.jsonl")
```

Fresh measurements use the dedicated large-runner workflow from a clean,
full checkout. It verifies the pinned Blood archive, fetches locked kv,
rebuilds the history inputs, compiles the temporary pilot and captures
`instance.jsonl` with its SHA-256. The runner needs Linux, Git, tar, Python
with SQLite and a C compiler. To regenerate the independent identifier input
using the default local package cache after fetching the pinned dependency,
run `scripts/instance-kv | cmp - scripts/instance-kv.json`.
