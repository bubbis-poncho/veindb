# Measuring indexed history and selective reads

See [the paired 100K, 1M and 10M run](../evidence/scale-0.0.27/README.md) for results, limits and raw samples.

[`scripts/scale`](../scripts/scale) runs a paired Linux experiment. It compares
the `vein/2` engine at `4de3666` with `vein/3` at `cd43e21`. Both releases use
Blood 0.0.27 and their locked dependencies. The driver extracts the pinned
Git trees into separate temporary directories, overlays the same
[benchmark consumer](../pilot/scale.blood) and builds each with `--release`.
The original layout only supports ascending indexes, so its catalog omits
the descending direction on `stamp`. Queries and input data are identical.

Use a full checkout containing both commits. Prepare the [0.0.27 compiler
and lock](#compiler-setup) and choose a fresh output filename. The default
is 100,000 rows. The
[scale workflow](../.forgejo/workflows/scale.yml) runs the full matrix on
one runner, in sequence, with one disposable store at a time.

```sh
scripts/scale --rows 100000 1000000 10000000 --output scale.jsonl
scripts/scale-report scale.jsonl
```

The Python driver uses the standard library, Git, tar, GNU du, GNU stat and
Linux process accounting. The temporary directory must support executable
files. The driver refuses to overwrite a measurement file. A successful
run ends with a JSON object containing `"complete": true`. Keep earlier
records for diagnosis if this marker is absent.

For the large fixtures the driver raises its own soft file descriptor
limit to 8,192 if needed, capped by the existing hard limit. It records
both limits before and after the adjustment. The database can hold open
many files for values stored separately from index tables. During long
ingests the driver samples open descriptors and available filesystem
space at 250,000-row intervals.

[`scripts/scale-report`](../scripts/scale-report) regenerates the cosine
reference, checks the recorded sample counts, quantiles, work counters,
throughput and result digests, and prints a Markdown comparison. It
needs the raw JSONL file and Python. It does not rebuild either engine.

## Workloads

- **Notes.** Each row stores its ascending ID as a JSON stamp and belongs
  to one project. Initial ingestion uses batches of 2,000 and includes
  fixture generation, commit and flush. At 100K the latest 20 results use
  a composite index. At 1M and 10M the same query exercises the unindexed
  top-K path and the layout comparison isolates primary storage. Check
  every returned ID against the known order. A separate prefix scan counts
  all vertices and edges.
- **Read locality.** Open a mapped owner 100 times. Eight out of ten
  requests hit a set of 32 IDs. The rest follow a deterministic stride of
  7,919. Measure open, the first point lookup and an immediate repeat of
  the same lookup separately. Verify both complete vertices. The first
  read starts with a fresh engine handle. The operating system's file cache
  remains available throughout.
- **Write churn.** Update a hot set of 16 IDs in 100 individual commits.
  Delete 16 more records, flush and check the final hot values and missing
  IDs. The overall timer includes mutation generation and sample reporting.
  Individual commit and delete timers exclude reporting.
- **History.** Use a separate 4,096-row store to bound the memory needed
  by whole-image recovery. Pin a branch, edit it ten times, advance main
  and require a retention conflict. Verify the proposed row and read the
  previous main value ten times with `AS OF REVISION`. Drop the branch,
  advance the history floor, flush and compare apparent store bytes. The
  reported change can be negative because obsolete tables can remain until
  compaction. Time restore from a logical archive and verify the restored
  store independently of the timer.
- **Retrieval.** Generate 4,096 vectors with 384 components. Compare exact
  cosine top-five IDs for unrestricted, 64-ID and 3,072-ID candidate sets
  against an independent Python dot-product calculation. Report HNSW
  recall at five with `ef=32` separately. Repeat ten distinct queries ten
  times for each mode. Repetition adds timing samples, with ten unique
  relevance judgments. Recall is specific to this synthetic corpus.

## Reading the evidence

Each process emits nanosecond samples, corresponding answers or work
counters, nearest-rank p50/p95/p99 and sample counts. For a single
observation all three quantiles are the same. Treat such phases as
one-time costs. Ten observations give a maximum for both p95 and p99.
A SHA-256 digest covers comparable answers after the built-in checks.
Work counters, archive sizes and approximate neighbors can differ.

`peak_rss_kib` is the Linux process high-water mark. `store_bytes` uses
`du -sb` on the source directory after each phase. `write_bytes` and
`cancelled_write_bytes` come from `/proc/PID/io` before process exit.
The driver divides kernel-accounted writes by the JSON property bytes
supplied in upserts. The numerator includes the cost of deletes and
storage metadata. Device firmware, filesystem compression, cancelled
writes and block reuse affect physical media traffic. Record these
limitations when comparing write amplification.

For interpretation, keep raw samples, CPU model, CPU affinity count,
filesystem, cgroup budget, compiler version, pinned engine hashes and
binary hashes together. Use [the selective check](../scripts/selective)
for deterministic per-change regressions. Run this longer experiment
separately before making latency or capacity claims.

## Compiler setup

Use Linux with a full Git checkout, Python 3, a C++17 compiler and both
pinned Blood releases. A workspace-aware `blood` launcher selects the
compiler in each temporary checkout. On CI with separate verified
archives, keep 0.0.28 on PATH and set `VEIN_BLOOD_027_DIR` to the absolute
directory containing the verified 0.0.27 executable. Only the historical
builds use that directory.

Populate the cache once for each lock. The 0.0.27 baselines below all
share the same lock. The two official locks reference different commits
of KV with identical package content hashes. For the historical layout
comparison alone, only the 0.0.27 setup in the subshell is needed.

```bash
set -euo pipefail
blood pkg fetch
(
    old=$(mktemp -d)
    trap 'rm -rf "$old"' EXIT
    git archive b265f6bf1df0625a38c64314d28eb4ce96ea13cb | tar -xf - -C "$old"
    cd "$old"
    if [[ -n ${VEIN_BLOOD_027_DIR:-} ]]; then export PATH="$VEIN_BLOOD_027_DIR:$PATH"; fi
    blood --version | grep -F 'blood 0.0.27 '
    blood pkg fetch
)
scripts/benchmark-test
```

The test replays the original layout receipt and exercises the 17 gates
on synthetic inputs, including expected failures. It does not measure
performance or require a compiler. The measured builds use
`blood --frozen build` in the archived workspaces. Keep their original
`workspace.blood` and `package.lock` files intact.

## Testing the current engine

The following commands compare a committed 0.0.28 candidate with the last
`vein/3` workflow revision, `b265f6b`, built with 0.0.27. Complete
[compiler setup](#compiler-setup) first. Run sequentially on one runner
with fresh output filenames and Linux process accounting.

```sh
blood --frozen build pilot.main --release -o ./vein-pilot
scripts/descriptor-check
scripts/storage-lab qualify storage.jsonl
scripts/paired pair1.jsonl --pair 1
scripts/paired pair2.jsonl --pair 2
scripts/paired pair3.jsonl --pair 3
scripts/paired-report storage.jsonl pair1.jsonl pair2.jsonl pair3.jsonl
```

Treat the results as a comparison of the two complete builds. The compiler
and engine revision both change, so the ratios cannot isolate either effect.
The new build records identify each revision, actual compiler, KV commit and
content hash, lock digest, consumer and entry point digests and binary digest.
The report requires these records to match across all three runs for each
side. The separate storage pilot must match the candidate revision, compiler
and lock. Older receipts with a single 0.0.27 header remain replayable.

The paired driver builds both revisions from Git, including a common
consumer. Save the exact commit ID of the working checkout before
building the separate pilot for storage and retrieval. Both builds in a pair use
the same input and runner. Pair two reverses execution
order. The older engine needs a process limit of 8,192. Each paired candidate
process runs with a hard and soft limit of 64. The report checks answer
digests, row counts, work, latency distributions, throughput and resource
limits. It compares medians across the three runs, including the median
of each run's p95. History and latest-first samples are small enough that
their p95 is the slowest observation.

The storage suite includes random-order inserts, hot rewrites, grouped
appends, larger values and a 10M sequential fixture. Its throughput counts
the initial load plus explicit maintenance. In the hot workload the write
ratio also includes the subsequent churn. Its process high-water mark
includes repeated opens and a complete mapped scan. The paired driver's
separate ingest process measures ingest peak RSS. The full-pass inventory
reports logical key/value sizes. Read [storage budgets](STORAGE.md) for
counter definitions. Run `scripts/storage-lab tune sweep.jsonl` for a
settings sweep and `scripts/storage-lab 100m large.jsonl` for the separate
100M-row experiment.

Run `scripts/allocations allocations.jsonl` separately to compare per-thread
Blood heap allocations, cumulative bytes allocated and buffer copies.
Both drivers measure the entire command including fixture construction,
validation and output. The default uses 100,000 indexed records for
ingest, reads and updates. Use `--rows 1000000` for the larger unindexed
fixture. The vector command always builds a separate 4,096-row store.
Compare these counters within a phase. Peak RSS measures a different cost.

### Synthetic retrieval

```sh
scripts/quality smoke small.jsonl
scripts/quality-report --suite smoke small.jsonl
scripts/quality-report-test
scripts/quality cluster cluster.jsonl
scripts/quality overlap overlap.jsonl
cat cluster.jsonl overlap.jsonl > retrieval.jsonl
scripts/quality-report retrieval.jsonl
```

Each large fixture contains 100,000 384-dimensional vectors in 512 topics
and 10,000 held-out queries. The overlap generator adds a second center.
A separate C++ implementation regenerates integer vectors and evaluates
all cosine rankings using 64-bit dot products. The engine executes raw
HNSW with a beam of 128, without policy fallback or audit correction.
For k=5 and 10 the driver measures every approximate query and takes
a deterministic stride sample of exact timings. It samples k=100 in both
modes. Recall is the mean fraction of reference neighbors present.
The report gives speedups for all observations and the matching subset.
It also verifies exact answers, raw IDs, sample counts, timing summaries
and oracle digests. Both fixtures must independently meet 99% recall
and 5× p95 speedup at k=5 and 10.

The `tune` suite uses a different seed. Run `stress` for uniform, skewed
and near-duplicate data at multiple dimensions. Concatenate tune then
stress output and use `scripts/quality-report --suite diagnostics`.
The pilot memory field is per invocation for records with
`memory_scope=pilot`. Older records include the maximum across prior child
processes. Synthetic recall alone cannot establish application relevance.

### Unchanged data and retrieval misses

`scripts/stretch stretch.jsonl` compares both versions with the same
uniform queries at ef=32. It also checks 1,024 unchanged primary keys
distributed across a million rows, after each of 128 hot update and flush
rounds. It counts the sampled values found in newly installed SSTs and
verifies the live values. Tables created and replaced within one flush
are outside this observation. A zero count means zero witnessed copies.
Replay with `scripts/stretch-report stretch.jsonl` to verify the sample
counts, rebuild the independent oracle, and see the combined cost of
loading and updating the database, including initial consolidation.
