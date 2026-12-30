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
  `7b87aed` baseline on 4,096 indexed rows. Follow the [compiler setup](SCALE.md#compiler-setup)
  for both versions. Use `scripts/retention FILE --replay` to check fixture
  answers, build records, timing samples and ratios. `scripts/refresh FILE` compares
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

## Supplemental storage and latency trials

Build a release pilot from a clean checkout before recording results. All outputs
below must be new paths. Keep the compiler, lock, commits, binaries, environment,
raw measurements and failed attempts together. These commands do not change
the sample counts of the original paired suite.

```sh
out=$(mktemp -d)
scripts/compaction-trace-test
scripts/compaction-trace "$out/trace.jsonl" --rows 10000000
scripts/compaction-trace "$out/trace.jsonl" --replay
scripts/compaction-recovery "$out/cuts.jsonl"
scripts/compaction-recovery "$out/cuts.jsonl" --replay
scripts/latency "$out/latency.jsonl"
scripts/latency "$out/latency.jsonl" --replay
```

The diagnostic pilot observes the pinned KV's CURRENT replacements after
directory sync. It streams file additions, retirements, level changes and
complete key bounds for synthetic fixtures only. Replay reconciles changes
with the live file sets and writer counters. Cross-V bytes count selected
destination files intersecting inputs that span the vertex prefix. Bounds
cannot tell which individual keys were overwritten or how much space can
be reclaimed. Tracing adds work, so use separate untraced comparisons for
performance. The process recovery supplement checks both sides of CURRENT
replacement, directory sync and retirement across a level promotion and a
compression rewrite. Keep the original process and archive suite as well.

The latency driver checks 100,000 indexed records, 2,000 mapped opens, 1,000
first and repeated reads in each of two locality groups, 2,000 selective
queries and 1,000 stable updates followed by reopen. The OS page cache is
available. Report p50, p95, p99 and the maximum separately for each operation.

Use `scripts/capacity-pairs smoke FILE` for the 100K harness check and
`scripts/capacity-pairs tune FILE` for individual 10M settings. The
`compare` suite runs three untraced 40M pairs against v0.2.0 in alternating
order. It requires a full checkout, both locked packages available offline
and a 64-descriptor process limit for both children. Each trial runs a
separate mapped scan checking every generated cell after measuring the
writer and its ordinary and mapped reopen checks. The comparison requires
a median write reduction of at least 15% with throughput, retained bytes
and whole-process peak RSS within 10% of the release. Use
`scripts/capacity-pairs replay FILE` to recheck the full observations.
Inspect L0 backlog, descriptor growth and the separate ingest-only memory
gate before accepting a result. Use [both pinned compilers](SCALE.md#compiler-setup).
The v0.2.0 release selects Blood 0.0.27 and the current candidate selects
0.0.28. This comparison includes the compiler change.

For an independently admitted 100M trial, run the existing
`scripts/storage-lab 100m FILE` once. Run `scripts/capacity-report FILE --gate`
to require the new full-scan receipt and absolute targets of 12 kernel bytes
per property byte and 150,000 rows/s through maintenance. Without the flag
the report remains compatible with older diagnostic receipts.

### Branch and retrieval comparisons

Build the release shared library with Blood 0.0.27 in a separate clean v0.2.0
worktree and the candidate library with Blood 0.0.28 in the current checkout.
If using separate compiler archives, prepend `$VEIN_BLOOD_027_DIR` to PATH
only for the release library build. Run
`scripts/history-pairs FILE --release RELEASE_WORKTREE --rows 100000`
and repeat with 1000000. Every pair uses the same seed and copy pilot and
the respective engine library. The six full qualification transcripts are
embedded in the result. Run `scripts/history-pairs FILE --replay` to check
the model and compare timings. High-water marks through deletion and
through setup are cumulative. They do not measure allocations by an
individual call. Keep the full 10M indexed preflight separate.

Use `scripts/retrieval FILE --cost-aware` and replay with the same flag
plus `--verify`. This offline diagnostic chooses a raw configuration on
tuning inputs and evaluates it on a separate uniform holdout. Both k values
must reach 99% recall and 5× overall and matched p95 speedup on tuning and
evaluation before recommending raw approximate search. Report packed rerank,
audit and fallback costs separately. The diagnostic leaves the runtime
policy unchanged. Use `scripts/quality-report --matched FILE` for the
additional matched timing check on both standard raw controls.

## Isolated KV boundary experiment

The normal build uses the official Blood 0.0.28 KV package, whose content is the same as in 0.0.27. A separate
experiment splits a merged table at the first key whose leading byte is
at least `V`. This keeps small journal ranges from sharing a file with
the next range of vertex IDs. KV can then move disjoint tables without
rewriting earlier vertices. Arbitrary IDs and updates can still overlap.
The experiment preserves the initial flush, MVCC filtering and atomic
manifest installation. Extra tables can cost space and read work.

Run from a clean Git checkout with Blood 0.0.28. Put the trial outside
the source tree. The preparation step creates a detached worktree, a
local Git repository for KV and a separate package cache. It verifies
both package hashes and the patched revision. The private lock contains
an absolute path, so the trial commit depends on the destination. Never
push that generated commit or use its lock in a distribution.

```sh
blood pkg fetch
trial=$(mktemp -d)
experiments/kv-boundary/prepare "$trial/run"
(
    cd "$trial/run/workspace" || exit 1
    export BLOOD_PKG_CACHE="$trial/run/pkgs"
    blood --frozen test graph/merge_boundary_tests.blood graph/failure_multilevel_tests.blood &&
    blood --frozen build pilot.main --release -o ./vein-pilot &&
    scripts/compaction-trace-test &&
    scripts/compaction-recovery "$trial/cuts.jsonl" &&
    scripts/compaction-trace "$trial/trace.jsonl" --rows 10000000
)
```

The trial enables the split by default only in its detached worktree.
Its controls require two final L3 tables, both retirements and zero
vertex-only overlap in the forced L1-to-L2 fixture. Use that worktree's
replay scripts for its process receipts. Run the official checks in the
original checkout as well. After preserving any evidence, use
`git worktree remove "$trial/run/workspace"` to unregister the disposable
worktree. The local dependency and isolated cache remain under the trial
directory. Adoption requires a separate dependency decision and a new
qualification of the accepted pin.
