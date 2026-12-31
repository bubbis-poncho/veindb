# VeinDB Benchmark & Verification Evidence

The [Waves 12–14 report](../docs/WAVES-12-14.md) explains the
[paired measurements](wave-12-14/paired.jsonl) for join counts, grouped
subscriptions, trail counts and exact cosine search with packed bounds.

The [Blood 0.0.28 upgrade report](../docs/BLOOD-0.0.28.md) covers the [current gate results](blood-0.0.28/). It has no new performance figures.

The [Blood 0.0.27 upgrade report](../docs/BLOOD-0.0.27.md) covers the [new qualification results](blood-0.0.27/) and paired comparison with Blood 0.0.25.

The historical measurements below use Blood `0.0.25` on Linux x86-64 against fresh disposable stores with validated checksums and real WAL synchronization.

## Summary of Recorded Measurements

### Binary Sizes & Whole-Program Modularity (`v2/profiles.json`, `v2/features.json`, `v2/modularity.json`)

| Consumer | Exact Size | Limit | Notes |
|---|---:|---:|---|
| Minimal (`profiles.minimal.main`) | **1,443,160 B (1.38 MiB)** | `< 2 MiB` | Core storage, EV03 codec, schemas, range indexes, native query |
| Standard (`profiles.standard.main`) | **1,607,256 B (1.53 MiB)** | `< 8 MiB` | Adds SQL joins, Cypher `MATCH`, dynamic graph projections |
| Full (`profiles.full.main`) | **2,019,968 B (1.93 MiB)** | `< 20 MiB` | All 8 optional feature families enabled together |
| C ABI shared library (`libvein.so`) | **1,719,552 B (1.64 MiB)** | — | `vein_v1_*` + `vein_v2_*` persistent sessions & optimistic txns |

Compiler reachability DCE is verified directly on emitted LLVM IR (`scripts/modularity-check`), confirming **912** optional API exclusions across minimal and the eight isolated feature builds.

### Point Reads, Open, Snapshots & Memory (`points.json`, `v2/local.json`)

1,024 `Item` records in a fresh file-backed store, warm host file cache, validated sum `1,571,328`, median of 3 trials:

| Operation | Median Latency |
|---|---:|
| VeinDB mapped native field (`EV03`) | **0.158 µs** |
| VeinDB mapped prepared SQL | **0.491 µs** |
| VeinDB Python ABI v1 mapped batch (`query_many`) | **1.653 µs** |
| SQLite 3.45.1 (Python, `PRAGMA synchronous=FULL`) | 6.794 µs |
| Kuzu 0.11.3 (Python) | 159.400 µs |
| DuckDB 2.0.1 (Python) | 208.657 µs |
| VeinDB Python ABI v1 open/close per call | 490.459 µs |

- **Caveat:** Explicit unmapped VeinDB reads take ~10.4 µs; sub-µs point lookups require `Database.open_mapped`.
- **Small store mapped open:** `0.483 ms` median.
- **Named snapshot (prepared writer):** `0.186 ms` slowest across 134 alternating write/snapshot runs (reopen-verified).
- **Idle RSS:** `3.10 MiB` (`3,176 KiB`) for the point client; `4.04 MiB` (`4,040 KiB`) in the C ABI store with **64** overlapping optimistic transactions open.

### Graph Traversal & Incremental Updates (`v2/local.json`, `updates.json`)

4,096 named vertices, 12,288 directed edges, 128 two-root depth-3 reverse walks (`8,233` verified visits):

| Path | Median Time |
|---|---:|
| Projected `walk_buffer` (caller-provided slice) | **12.74 µs** |
| Projected `walk_into` (reused buffer) | **14.79 µs** |
| Direct live walk, warm bounded adjacency pages | **0.189 ms** |
| Direct live walk, cold first pass | **1.760 ms** |
| Incremental refresh (16 commits × 1 edge) vs full rebuild | **0.335 ms** vs **19.234 ms** (**57×**) |

### Durable Single-Writer Updates (`durable.json`, `v2/local.json`)

1,000 warmup + 2,000 individually synchronized read-modify-write transactions over 32 slots (no group commit), `strace`-verified WAL sync before acknowledgement + `SIGKILL` recovery check:

| Engine / Mode | Median Updates/s |
|---|---:|
| VeinDB prepared WAL (`reserve_writes` + Linux `fdatasync`) | **5,127** (sustained 5,064–5,420) |
| SQLite 3.45.1 (Python, WAL + `FULL` sync) | 4,948 |
| VeinDB unprepared WAL (full `fsync`) | 2,405 |
| Kuzu 0.11.3 (Python, 256 MiB pool) | 1,006 |
| DuckDB 2.0.1 (Python, 1 thread, 128 MB limit) | 911 |

### Larger-Than-RAM & Deterministic Crash Testing (`capacity.txt`, `guest.txt`, `copy-power.log`)

- **Out-of-RAM QEMU guest (`guest.txt`):** 112 MiB physical RAM (`65,324 KiB` MemTotal), 0 swap, 1 vCPU. Wrote **128 MiB** (`16,384 × 8 KiB`), flushed, reopened, streamed, executed a descending disk-spilled SQL `ORDER BY` (`135,102,464` spilled bytes), paged-scrubbed `16,899` keys, copied to a fresh store, reopened, and verified exact sum `134,209,536`.
- **Simulated power cuts (`copy-power.log`):** 696 deterministic power cuts across 87 mutating edges via Blood `SimFs` + `WitnessDisk`; 100% source preservation, 0 corrupt destinations, plus 4 interior WAL gaps recovered via `WalReceipt`.

## Reproduce Locally

```sh
blood pkg fetch
scripts/check
scripts/abi-check
scripts/profile-check
scripts/feature-check
scripts/modularity-check
scripts/v2-trials ./vein-pilot --proof
scripts/measure ./vein-pilot
scripts/updates ./vein-pilot
scripts/capacity
```

For cross-engine comparisons (`scripts/compare`, `scripts/durable`), use a Python 3 environment with `duckdb` and `kuzu` installed plus `strace` on Linux.
