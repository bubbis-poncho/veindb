# VeinDB upgrade to Blood 0.0.27

**Local qualification passed on 2026-12-30.** The workspace and CI now select 0.0.27. The core retains its single locked `kv` dependency and filesystem-only capability. The largest measured gain was in ordinary file-backed reads.

| Baseline or input | Revision |
|---|---|
| VeinDB OSS | `bb5fce63beaccc635af44cc0eb7088fda816cd35` |
| Original Blood and locked `pkg/kv` | `v0.0.25` at `427981f4d5a53da52eaa1f70b75170bd23c2de46` |
| [0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26) · [UPGRADE.md](https://github.com/anomalyco/blood/releases/download/v0.0.26/UPGRADE.md) · [API diff](https://github.com/anomalyco/blood/releases/download/v0.0.26/api-diff.txt) | `5e39bf1df33b6f948a10ad29dc8060682bf0233d` |
| [0.0.27 release](https://github.com/anomalyco/blood/releases/tag/v0.0.27) · [UPGRADE.md](https://github.com/anomalyco/blood/releases/download/v0.0.27/UPGRADE.md) · [API diff](https://github.com/anomalyco/blood/releases/download/v0.0.27/api-diff.txt) | `635fdfc3b31d20361847ba01d5da6d3fd8193937` |

## Migration and rollout

**Start with fresh directories.** The change to WyHash in 0.0.26 changed how [kv routes keys and probes Bloom filters](https://github.com/anomalyco/blood/blob/v0.0.27/pkg/kv/key_hash.blood). Its SST v4 reader rejects v3 files with `Error.Corrupt`. Rebuild stores and disk projections from original data. Preserve old stores with their matching binaries. The upgrade provides no cross-version restore or conversion guarantee.

1. Installed versioned toolchains, leaving the host default unchanged. Applied the release guides in order in isolated copies, including `blood pkg update`, both `blood rewrite --to … --from …` previews and their `--apply` passes. The 0.0.26 checkpoint passed 11 storage tests. Neither rewrite required automatic edits. The [new lock](../package.lock) resolves the 0.0.27 tag and content hash.
2. Verified the [WAL reservation](../graph/log_reserve.blood) and [prefix recovery](../graph/salvage.blood) assumptions against the [pinned decoder](https://github.com/anomalyco/blood/blob/v0.0.27/pkg/kv/wal.blood). Added [storage regressions](../graph/storage_modes_tests.blood) for ordinary and mapped writes, large values, pinned reads during compaction, opposite-mode reopen, failed mappings and invalid mapped data.
3. Updated the [modularity checker](MODULARITY.md) for shared source metadata across specialized LLVM definitions. Retained all positive and negative checks. Web Explorer now reads a complete bounded request even when its headers and body arrive separately. The split request failed on the previous binary too.
4. Rebuild the pilot, clients and examples together. The OSS candidate is locally verified. Publication and hosted CI remain separate. Downstream consumers can pin the published OSS revision with the Blood and kv revisions above when ready. Each deployment owns its own store lifecycle.

## Qualification

| Check | Result |
|---|---|
| [Core gate](../evidence/blood-0.0.27/check.log) | 185 passed, zero skipped or refused, typecheck clean, zero lint findings, release pilot smoke passed |
| [Faults](FAULTS.md) and [process recovery](../evidence/blood-0.0.27/local.json) | 624 simulated cuts across commit, migration, flush, compaction and restore, plus 696 paged-copy cuts. Four of 64 WAL schedules used prefix recovery. The SIGKILL worker recovered all 50 measured acknowledgements. |
| [C ABI](../evidence/blood-0.0.27/abi.log) | C, C++17, Python, Go and Rust passed against a freshly built shared library. Temporary build paths are redacted. |
| [Examples](../evidence/blood-0.0.27/examples.log) | Five tests included in the workspace total. All three [release binaries](../evidence/blood-0.0.27/examples.sha256) built. The two CLI demos and local Web Explorer overview and query requests passed. |
| [Sizes](../evidence/blood-0.0.27/profiles.json) | Minimal 1,368,192 bytes, standard 1,513,024, full 1,877,352. All below the 2, 8 and 20 MiB limits. |
| [Feature builds](../evidence/blood-0.0.27/features.json) and [LLVM inventory](../evidence/blood-0.0.27/modularity.json) | Minimal and eight single-feature consumers passed, including 912 API exclusions. |
| [Capacity](../evidence/blood-0.0.27/capacity.log) | Scrub, descending sort, streaming aggregate, copy and reopen passed for 16,384 rows with 128 MiB of payload under a 96 MiB address-space limit. Peak RSS was 18,176 KiB on both the final run and [baseline](../evidence/blood-0.0.27/baseline-capacity.log). |

The power tests simulate storage failures. The process test leaves the OS page cache intact. Neither qualifies physical power-loss behavior.

## Paired performance results

Linux x86-64, AMD Ryzen 7 7800X3D, ext4 on local NVMe, Clang 18, release pilots with identical benchmark source. The host was shared and the OS file cache was warm. Each reader opened a new fixture with three interleaved, flushed tables. Each batch did 1,024 operations. The checked sum was 1,571,328. Open time and fixture creation were outside the timed batches.

| Median batch time over 60 alternating pairs | 0.0.25 | 0.0.27 | Baseline time / candidate time |
|---|---:|---:|---:|
| Ordinary field hits, warm pass | 7.291 ms | 0.273 ms | 26.7× |
| Ordinary in-range misses | 2.060 ms | 0.105 ms | 19.6× |
| Ordinary prepared SQL hits | 7.579 ms | 0.708 ms | 10.7× |
| Mapped field hits, warm pass | 0.214 ms | 0.214 ms | 1.0× |
| Mapped prepared SQL hits | 0.668 ms | 0.668 ms | 1.0× |

All 60 pairs favored 0.0.27 for the three ordinary read batches. Separate traces counted 37,391 vs 26 SST `pread64` calls over the **entire ordinary reader**, including open. Both mapped readers made three SST mappings and zero SST `pread64` calls. [The new engine](https://github.com/anomalyco/blood/blob/v0.0.27/pkg/kv/README.md) retains eligible table metadata and processes cached hits in place. Ordinary reader median peak RSS was 3,584 KiB on both versions. Allow for up to 4 MiB of retained metadata per eligible table plus an index as table counts grow.

Three six-pair runs covered graph walks, single-table reads, 128 snapshots and ordinary and reserved commits. Each write trial used 32 records, 1,000 warmups and 2,000 measured updates. Separate traces confirmed 50 `fsync` calls before acknowledgements for ordinary writes and 50 `fdatasync` calls for reserved writes on both versions. Tail latencies were sampled separately. Some run medians moved more than 5% in both directions as host load varied. The third run restricted both pilots to logical CPU 6. The longer read-only comparison above resolved the inconsistent mapped timings. No general speedup is claimed for graph walks or writes.

See [paired measurements and toolchain hashes](../evidence/blood-0.0.27/comparison.json), [all 60 read pairs](../evidence/blood-0.0.27/reads.jsonl), [gate inputs](../evidence/blood-0.0.27/inputs.sha256) and [client hashes](../evidence/blood-0.0.27/clients.sha256). The comparison stores per-run medians and raw report hashes. The 0.0.25 comparison pilot used the original engine with the same three pilot files as the candidate.

## Reproduce

With both toolchains installed, run from the repository root on Linux with the [build prerequisites](../CONTRIBUTING.md), GNU time and strace. Use a disposable checkout for the original engine. The benchmark runner creates a new store for every independent trial.

```bash
set -euo pipefail
results=$(mktemp -d)
mkdir "$results/old"
git archive bb5fce63beaccc635af44cc0eb7088fda816cd35 | tar -xf - -C "$results/old"
cp pilot/{main,durable,control}.blood "$results/old/pilot/"
(cd "$results/old" && blood --version && blood pkg fetch && blood --frozen build pilot.main --release -o ./vein-pilot)
blood --version
blood pkg fetch
scripts/v2-check "$results/gate"
scripts/capacity
scripts/upgrade-trials "$results/old/vein-pilot" ./vein-pilot --rounds 6 > "$results/paired.json"
scripts/upgrade-trials "$results/old/vein-pilot" ./vein-pilot --reads-only --rounds 60 > "$results/reads.json"
```

A future [Parquet writer](https://github.com/anomalyco/blood/blob/v0.0.27/pkg/parquet/README.md) experiment can stream flat query results in bounded row groups from a separate consumer. It remains outside this upgrade and adds no dependency to the core.
