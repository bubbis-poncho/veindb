# Measuring indexed history and selective reads

See [the paired 100K, 1M and 10M run](../evidence/scale-0.0.27/README.md) for results, limits and raw samples.

[`scripts/scale`](../scripts/scale) runs a paired Linux experiment. It compares
the `vein/2` engine at `4de3666` with `vein/3` at `cd43e21`. Both releases use
Blood 0.0.27 and their locked dependencies. The driver extracts the pinned
Git trees into separate temporary directories, overlays the same
[benchmark consumer](../pilot/scale.blood) and builds each with `--release`.
The original layout only supports ascending indexes, so its catalog omits
the descending direction on `stamp`. Queries and input data are identical.

Use a full checkout containing both commits. Fetch the locked package once
and choose a fresh output filename. The default is 100,000 rows. The
[scale workflow](../.forgejo/workflows/scale.yml) runs the full matrix on
one runner, in sequence, with one disposable store at a time.

```sh
blood pkg fetch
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
