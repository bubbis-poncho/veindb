# Changelog

All notable changes to **VeinDB** are documented here.

## [0.6.0](https://github.com/bubbis-poncho/veindb/releases/tag/v0.6.0) — Alpha

- [Release and upgrade guide](docs/RELEASE-0.6.0.md). The store format and KV lock stay unchanged. Blood consumers with exhaustive search enum matches need to handle `BoundedExact`.
- SQL and MATCH can count supported joins and two-hop trails without materializing every pair. [Live counts](bindings/WORKFLOWS.md#scalar-count-watches) work in C, C++, Go, Python and Rust.
- Blood adds [ordered distinct pairs](docs/CYCLE.md), opt-in packed execution, [adaptive four-hop traversal](docs/BRIDGE.md) and [plan observations](docs/QUERY_OBSERVATIONS.md).
- [Bounded exact search](docs/PACKED_BOUNDS.md) can skip full vector reads. Blood also adds [batch retrieval](docs/SEARCH_BATCH.md) and [certified cosine decisions](docs/CERTIFIED_COSINE.md).

## [0.5.0](https://github.com/bubbis-poncho/veindb/releases/tag/v0.5.0) — Alpha

- [Release measurements and upgrade guide](docs/RELEASE-0.5.0.md).

- [Wave 11](docs/WAVE-11.md) adds filtered grouped join watches to Blood and all five clients. Existing subscriptions reuse a bounded journal cache.
- Signed sums now tolerate intermediate overflow when the final total fits. Final overflow still fails before publication.
- [Native row checkpoints](docs/RESUME.md) support opt-in acknowledgment and recovery. The database format and KV lock stay unchanged.

## [0.4.0](https://github.com/bubbis-poncho/veindb/releases/tag/v0.4.0) — Alpha

- [Release measurements and upgrade guide](docs/RELEASE-0.4.0.md). Existing applications can keep their word queries and opt in to richer matching.

- [Native lexical search](docs/LEXICAL.md) adds an optional standalone Blood index and committed-head projection, with operation 41 in five clients.
- [Persistent single-word queries](docs/POSTINGS.md) reuse compressed pages within an open handle and stream oversized tails. The storage format and KV lock stay unchanged.

## [0.3.0](https://github.com/bubbis-poncho/veindb/releases/tag/v0.3.0) — Alpha

- [Release measurements and upgrade guide](docs/RELEASE-0.3.0.md). Secondary index scans reuse lookup buffers and preserve the point cache.

- [Head checkpoints](docs/history.md#memory-during-retention) verify and stream live vertices in order, preserving the existing journal format and atomic publication.
- Paired benchmarks record the compiler and locked KV separately for each side. Frozen baselines keep their original compiler.
- **Deletes in a commit.** [`db.commit_with(changes, deletes, mode)`](docs/WRITE-V2.md#deletes-in-a-commit) publishes writes and vertex deletions as one revision. Deleted rows release their names and unique keys to the rest of the batch.
- **The key behind a duplicate.** After a commit, merge or migration fails with `Error.Duplicate`, [`db.last_clash()`](docs/catalog.md#which-key-was-taken) gives the index or name, the rejected row and the stored owner. `Error` itself is unchanged.
- Upgraded the workspace, CI and locked `kv` to [Blood 0.0.28](docs/BLOOD-0.0.28.md). `kv` has the same content as in 0.0.27, so the compiler upgrade alone needs no store rebuild.

## [0.2.1](https://github.com/bubbis-poncho/veindb/releases/tag/v0.2.1) — Alpha

- Reduced memory use and latency for branch search, deletion and merge when the branch base and catalog still match the current store. See [measurements and limits](docs/RELEASE-0.2.1.md).
- Added regression coverage for deletion restrictions, missing records, ownership changes and graph traversal across record kinds.
- Added compaction tracing, recovery checks and paired performance tools. The release keeps the official KV dependency, Blood 0.0.27 and the `vein/4` format.

## [0.2.0](https://github.com/bubbis-poncho/veindb/releases/tag/v0.2.0) — Alpha

- Added [release measurements and upgrade guidance](docs/RELEASE-0.2.0.md) and a [reproducible qualification suite](docs/QUALIFICATION.md) for indexed workloads, process interruption, archive restore and retrieval.
- Flat session indexes now refresh from short retained journal tails. History gaps and incompatible options trigger reconstruction.
- Pinned references block retention before replay. Deletion merges with an unchanged schema update affected derived keys in the same atomic publication.
- Extended the [five client bindings](bindings/WORKFLOWS.md) with shared checks for branch search, conflict handling and reactive queries.

- **New store format `vein/4`** uses revision-stamped primary records for [indexed historical point reads](docs/history.md) and preserves [keyed branch overlays](docs/BRANCHES.md). A historical copy is written when a row is displaced. Rebuild `vein/2` and `vein/3` stores in fresh directories.
- Added [descending scalar index fields](docs/query.md) for early termination of ordered queries, with ascending ID ties.
- Added [reusable search caches](docs/SEARCH.md), optional persisted HNSW links, incremental posting updates, direct filtered search and [hybrid ID planning](docs/HYBRID.md).
- Added [incremental watches](docs/WATCH.md) for ordered windows, graph neighbors and exact cosine results.
- Upgraded the workspace, CI and locked `kv` to [Blood 0.0.27](https://github.com/anomalyco/blood/releases/tag/v0.0.27). Rebuild the pilot and shared library together.
- **Breaking storage change.** Recreate stores and disk projections in fresh directories from source data. The [SST v4 change in Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) causes `kv` to reject older v3 tables with `Error.Corrupt`. Keep the original directories untouched.
- Added [paired read and durable write trials](docs/BLOOD-0.0.27.md) and regression tests for ordinary and mapped storage across flush, compaction and reopen.
- Fixed Web Explorer dropping a query body that arrived after its HTTP headers. The local demo handles a single fixed-length request up to 64 KiB per connection.

## [0.1.0] — Initial Public Release

### Core Storage & Transactions
- Embedded single-process multi-model engine written in [Blood](https://github.com/anomalyco/blood) `0.0.25` with zero external daemon (`caps: [.Fs]`).
- Native binary record format (`EV03`) with selective binary-search field reads, exact nibble-packed `Decimal`, `Timestamp`, `Uuid`, `Bytes`, `Vector`, and `xxh64` integrity checksums.
- Optional typed schemas (`Catalog`), versioned atomic migrations, and transactional ordered secondary indexes (composite, unique, partial, covering).
- Linear `Database` and `Transaction` handles with savepoints, rollback, MVCC snapshots, streaming cursors, and up to **64 overlapping optimistic transactions** per owner.
- Explicit WAL pre-allocation (`reserve_writes`) with `fdatasync` achieving **5,127 durable updates/s** on Linux.
- Disk-spilling SQL & historical execution, paged integrity scrubbing (`scrub`), bounded live store copies (`copy_to`), verified WAL prefix salvage (`WalReceipt`), and deterministic filesystem fault simulation via Blood algebraic effects.

### Multi-Model Queries, Graph, Search & Time Travel
- **SQL & Historical SQL:** Prepared `SELECT` with `?` bindings, indexed/hash inner joins, uncorrelated `IN` subqueries, `GROUP BY` aggregates, `ROW_NUMBER`/`RANK`/`DENSE_RANK` window functions, `EXPLAIN` / `EXPLAIN ANALYZE`, and full `AS OF <snapshot>` historical relational queries.
- **Graph Engine & Cypher `MATCH`:** Bounded live adjacency page cache (**0.189 ms** for 128 two-root walks), reusable immutable CSR projections (`walk_into` at **14.79 µs**, `walk_buffer` at **12.74 µs**), incremental `DynamicProjection`, standalone `DiskProjection`, and mixed-direction Cypher `MATCH` chains up to 64 hops.
- **Integrated Search & Unified Hybrid SQL:** Transactional BM25 postings, trigram substring/fuzzy search, 2D spatial R-tree, interval/temporal indexes, bitmap intersections, exact/HNSW/int8-packed `AdaptiveVectors`, and single-snapshot `HybridSql` combining relational, text, vector, and graph distance.
- **Versioned Storage:** Copy-on-write writable branches (`branch`, `edit_branch`, `migrate_branch`, `diff`, `merge`, `drop_reference`), named snapshots (**0.186 ms** max across 134 runs), bitemporal `VALID AT ... AS OF ...` SQL, and full/differential checksummed archives (`VEINDB*` / `VEINDD*`).
- **Analytics, Reactive Queries & Self-Tuning:** Batched columnar scans with zone maps and adaptive cache promotion, `RowWatch` and filtered `SUBSCRIBE ... GROUP BY` incremental subscriptions, and a measured reversible index `Advisor`.

### Bindings, Packaging & Showcase
- Shared library `libvein.so` (`vein_v1_*` stateless + `vein_v2_*` persistent session & optimistic transaction ABI) with C, C++17, Python, Go, and Rust bindings.
- Whole-program dead-code elimination verified on LLVM IR (`1.38 MiB` minimal · `1.53 MiB` standard · `1.93 MiB` full).
- Installable AI coding agent skill (`skills/veindb/SKILL.md`), dark-mode static website (`site/`), and three standalone Blood example apps (`examples/agent-brain`, `examples/web-explorer`, `examples/sbom-radar`).
