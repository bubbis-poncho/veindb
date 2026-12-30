# Reproducing embedded qualification

These experiments use synthetic data, one writer, disposable directories and
Linux process accounting. Keep the executable, lockfile, compiler version,
kernel, filesystem, CPU, cgroup limits, source commit and unmodified receipts
together. Use a clean checkout and new output paths for every run. Failed
runs are evidence too. The existence of these tools confers no release status.

## Build and short controls

Use Blood 0.0.28 with the checked-in lock. Run from the repository root.
Use the normal release gates in addition to the controls below.

```sh
blood pkg fetch
scripts/check
scripts/abi-check
scripts/profile-check
scripts/feature-check
scripts/modularity-check
scripts/descriptor-check
blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so
out=$(mktemp -d)
scripts/qualify "$out/smoke.jsonl"
scripts/recovery "$out/deaths-smoke.jsonl" --smoke
scripts/retrieval "$out/search-smoke.jsonl" --smoke
```

The binding gate also checks small stores against Python maps at every
retained revision and compares five subscriptions with recomputation.
The smoke client mutates a completed receipt to exercise dropped, duplicated,
reordered, stale, truncated and forged observations. A failed operation
records the first failing prefix and keeps the local store. Recreate it in
a fresh directory with `scripts/qualify NEW.jsonl --reproduce FAILED.jsonl`.
A prefix that no longer fails produces a diagnostic receipt only.

## Recovery

`scripts/recovery FILE` runs ordinary and mapped owners, 20 clean controls,
1,000 deterministic process kills and four archive cases. The observer
records intent and acknowledgements outside the child store. A kill after
acknowledgement must retain the change. Pending writes must recover exactly
the old or the complete new state. Some cuts repeat the same write boundary
with different data. An incomplete restore destination may be absent or
refuse to open. Full and differential restores compare against an independent
model after two opens. Run `scripts/recovery FILE --replay` without a database
to check the schedule and model digests.

The graph test suite separately exercises simulated filesystem faults and
power loss. An interior WAL gap that refuses to open still requires recovery
from a verified backup. Preserve the affected directory and restore into a
new directory, then check the recovered revision against the external ledger.
Process interruption leaves the host filesystem alive. Physical power loss,
storage controller behavior and other filesystems require separate evidence.

## Indexed workload

```sh
scripts/qualify "$out/small.jsonl" --rows 100000 --seconds 300
scripts/qualify "$out/medium.jsonl" --rows 1000000 --seconds 600
scripts/qualify "$out/preflight.jsonl" --rows 10000000
```

Each run creates a descending composite index, reads the seed journal in
2,000-row batches, and shares the same database with a small graph and vector
corpus. It searches a pinned proposal twice, edits and deletes, checks
invalidation, merges, tests a blocked checkpoint, advances the floor and
reseeds live queries. The branch cache retains one view up to the request's
byte ceiling. Its default remains 64 MiB. The large fixture explicitly allows
2 GiB of logical query data, 30M examined rows and 10,001 buffered rows.
Actual process memory can be much larger, especially during branch edits,
historical scans, checkpoints and copies.

A cycle has six point reads, two ordered queries, four commits with linked
edge additions and removals, a historical point and branch diff, a five-watch
poll and feed page, two hybrid searches and two maintenance or status requests.
Five of the six point reads use the hot 1% of keys. One maintenance request
in twenty cycles drains pending storage work. The observer persists the
current interval outside the worker directory, compares each reply with
independent expectations, then stores a transcript digest and per-operation
latencies for each completed interval. Timings use worker nanoseconds.
Throughput includes observer overhead. Every 15 minutes within a long run
the client drains maintenance, reopens, resumes the previous feed page and
reseeds watches. It checks the pending conflict, streams the entire indexed
population after reopen, scrubs while copying to a new store and queries
historical order from the copy. The checkpoint remains an indivisible event.
The copy budget allows 2 GiB for a page and 30M probes.

Only after the smaller runs and full preflight pass on the frozen candidate,
run one uninterrupted 120-minute mixed interval in a separately admitted
job with time for setup and final verification. The timer excludes setup
and final verification. Preserve incomplete runs and review failures before
scheduling another trial.

```sh
scripts/qualify "$out/soak.jsonl" --rows 10000000 --seconds 7200
scripts/soak-report "$out/small.jsonl" "$out/medium.jsonl" "$out/preflight.jsonl" "$out/soak.jsonl"
```

Use `scripts/qualify FILE --replay` for one workload receipt. The report
checks revision, binary and lock identity, timing samples, digest order and
resource counters. Investigate sustained RSS growth over 10% at comparable
post-reopen intervals. The journal grows during this test. Review process
and managed descriptors separately. The 128 MiB sequential ingest target
in the [storage gates](SCALE.md) does not apply to a full historical image.

## Paired and diagnostic experiments

* `scripts/retention FILE` compares three alternating pairs against the
  previous release on 4,096 indexed rows. That baseline selects Blood
  0.0.27, so the pair works only up to `abca565`. `scripts/refresh FILE` compares
  short flat-index refreshes with cold rebuilds over the same mutations on
  100K rows. A change in the allowed byte budget forces the cold path.
  A refreshed query reports a cache miss. Same-revision reuse reports a hit.
  A history gap, incompatible options or a long tail forces reconstruction.
* Keep all 17 [paired gates](SCALE.md) and both raw retrieval controls.
  Reuse one revision across all receipts. Inspect errors and missed
  thresholds even when the experiment itself finished successfully.
* `scripts/retrieval FILE` tunes on uniform probes and evaluates a disjoint
  seed with an independent C++ reference. `scripts/retrieval FILE --verify`
  recomputes the reference. Packed reranking and policy audits are diagnostics.
  Keep exact search as the default. Neighbor recall on generated vectors
  cannot establish relevance for an application.
* `scripts/storage-lab 100m FILE` and `scripts/capacity-report FILE` assess
  a separate optional tier. Live level bytes describe occupancy. Rewrite
  counters describe engine traffic. Linux write bytes do not measure internal
  SSD writes. Exact overlap per compaction requires additional KV telemetry.
