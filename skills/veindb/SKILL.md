---
name: veindb
description: Build apps, queries, and embedded storage with VeinDB — a compact multi-model database (documents, SQL, Cypher graph, BM25 full-text, HNSW vectors, spatial R-tree, columnar analytics, CoW branches, bitemporal time travel, and reactive subscriptions) written in Blood 0.0.28 with C, C++, Python, Go, and Rust bindings.
---

# VeinDB

In-process embedded multi-model database written in [Blood 0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28). One application owns each store directory. The core uses filesystem access only (`caps: [.Fs]`).

> **VeinDB 0.6.0 alpha.** Use a trusted local filesystem and keep source data rebuildable. Blood 0.0.25 stores can contain incompatible SST v3 files. Preserve those directories and rebuild from source in fresh directories.

For all-word, phrase or weighted text search, see the [lexical guide](../../docs/LEXICAL.md). Keep a `vein_text.Cache` across requests on committed main. Use `db.search_postings` for direct lookups on a declared word index. [Client operation 41](../../bindings/WORKFLOWS.md#lexical-search) requires an idle v2 writer.

## Quick Setup

Run `blood --version` at the repository root and confirm `0.0.28`. With Blood's toolchain manager, install the pin using `blood toolchain install 0.0.28`.

### In a workspace member (`package.blood`)

Add your application directory to the workspace members alongside `graph`. Refer to the local package by name.

```blood
Package {
    name: "my_app"
    caps: [.Fs, .Stdio]
    deps: [
        Dep { name: "vein", caps: [.Fs] }
        Dep { name: "kv", source: .Blood, caps: [.Fs] }
    ]
}
```

### Shared library for C / C++ / Python / Go / Rust
```sh
blood pkg fetch
blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so
```

## Core Laws (Never Violate)

1. **`Database`, `Transaction`, and `DiskProjection` are `linear struct`s:** You MUST consume every handle. Use `errdefer db.close_quiet()` inside a block and `db.close()?` outside on success.
2. **Fresh directories for `create` and `restore`:** `Database.create(path)` refuses existing directories (fails `Error.AlreadyExists`). `Database.open(path)` / `Database.open_mapped(path)` require an existing `CURRENT`.
3. **One exclusive owner per directory:** Never open the same store directory from two processes concurrently. Use `db.snapshot()` / `db.committed_image(...)` or `vein_v2` `SNAPSHOT` handles for concurrent readers.
4. **Choose the open mode.** Use `Database.open(path)` under tight virtual address-space limits. [Blood 0.0.28 kv](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/kv/README.md) can retain up to 4 MiB of metadata per eligible table plus an index. Compare `Database.open_mapped(path)` when the process has room for file mappings.
5. **Durable writes.** Call `db.reserve_writes(2097152)?` once before write bursts to switch Linux WAL commits to `fdatasync` on the reserved segment. Always finish with checked `db.close()?` so unused padding rotates cleanly.

New stores use `vein/4`. Rebuild `vein/2` and `vein/3` stores in fresh directories with the original data. Preserve older directories and their matching binaries until verification.

## Essential Blood Idioms

### Open, Commit, Walk, Close
```blood
let db = vein.Database.create(path)?
{
    errdefer db.close_quiet()
    db.commit(vein.Batch {
        vertices: [
            vein.Vertex { id: 1, kind: "File", name: "main.blood", props: r#"{"lines":120}"# },
            vein.Vertex { id: 2, kind: "File", name: "store.blood", props: r#"{"lines":410}"# },
        ],
        edges: [vein.Edge { src: 1, dst: 2, label: "Imports" }],
    })?
    let blast = db.walk([2], "Imports", .In, 3, 100)?
    // blast.rows: [Visit { id: 2, depth: 0 }, Visit { id: 1, depth: 1 }]
}
db.close()?
```

### Delete and Write in One Commit
```blood
db.commit_with(vein.Batch { vertices: [replacement] }, [old_id], .Cascade)?
// After Error.Duplicate, db.last_clash() names the index or vertex name.
```

### Reusable Fast Graph Traversals (V2)
```blood
let proj = db.project("Imports", .In)?
let scratch = vein.Scratch.new()
let out = vein.Walk {}
for id in roots {
    proj.walk_into(mut scratch, [id], 3, 100, mut out)?
    // Reuse out.rows without re-allocating
}
// Or zero-alloc fixed slice:
let buf = Vec.filled<vein.Visit>(64, vein.Visit { id: 0, depth: 0 })
let res = proj.walk_buffer(mut scratch, [2], 3, mut buf.slice_mut(0, 64))?
```

### Typed Schemas & Transactional Indexes
```blood
let cat = db.catalog()?
cat.version += 1
cat.indexes.push(vein.Index { name: "terms", kind: "Doc", fields: ["text"], full_text: true })
cat.indexes.push(vein.Index.spatial("geo", "Doc", "point"))
cat.indexes.push(vein.Index.interval("when", "Doc", vein.IntervalFields { begin: "start", end: "end" }))
cat.indexes.push(vein.Index.search("rank", vein.SearchOptions {
    kind: "Doc", text_field: "text", vector_field: "vec", dimensions: 4, storage: .HnswPacked,
}))
db.migrate(cat)?
```

### SQL, Historical SQL, Cypher `MATCH`, and Unified Hybrid SQL
```blood
// Prepared relational SQL
let q = vein.Query.prepare("SELECT id, name FROM Doc WHERE price >= ? ORDER BY id LIMIT 10")?
let rows = db.query_bound(q, [.UInt(10)], vein.QueryBudget {})?

// Historical relational SQL (joins, GROUP BY, RANK over a snapshot)
let past = db.read("SELECT SUM(price) FROM Doc AS OF v1", [], vein.QueryBudget {})?

// Bitemporal SQL (valid time + transaction time)
let bitemp = db.read(
    "SELECT price FROM Doc VALID AT ? USING (start, end) AS OF v1",
    [.Int(12)], vein.QueryBudget {},
)?

// Cypher-style MATCH (up to 64 hops, mixed directions, $params)
let cypher = db.read(
    "MATCH (a:File)-[:Imports*1..3]->(b:File) WHERE a.name = $f RETURN b.name ORDER BY b.name LIMIT 20",
    [], vein.QueryBudget {},
)?

// Unified Hybrid SQL: Relational + BM25 + Vector + Graph Distance in ONE snapshot
// Construct once and reuse across requests, including after writes.
let cache = vein.SearchCache.new("rank", .HnswPacked, vein.SearchCachePolicy {})
let hsql = vein.HybridSql.prepare(r#"SELECT d.id, a.name, hybrid_score(d) AS score
    FROM Doc d JOIN Author a ON d.author = a.id
    WHERE d.price >= 10 AND text_match(d.text, 'energy')
      AND vector_similarity(d.vec, $v) > 0.8 AND graph_distance(a, $root) <= 2
    ORDER BY score DESC LIMIT 5"#)?
let args = vein.HybridArgs { values: Map.new(), label: "Wrote", direction: .In }
args.values.insert("v", .Vector([1.0, 0.0, 0.0, 0.0]))
args.values.insert("root", .Scalar(.UInt(1)))
let hits = db.cached_hybrid_sql(mut cache, hsql, args, vein.QueryBudget {})?
```

### Time Travel, Copy-on-Write Branches & Reactive Subscriptions
```blood
db.name_snapshot("baseline")?
db.branch("experiment", "baseline")?
db.edit_branch("experiment", changes)?
let proposed = db.branch_vertex("experiment", 42)?
let delta = db.diff("experiment")?   // Inspect exact vertex/edge diff
db.merge("experiment")?              // Or db.drop_reference("experiment")?

// Incremental grouped subscription (no full-table rescan on poll)
let sub = db.subscribe_bound(
    "SUBSCRIBE SELECT dept, SUM(price) FROM Doc WHERE price >= ? GROUP BY dept",
    [.UInt(10)],
)?
// After commits:
let events = db.poll(mut sub, 16)?
let agg = sub.total("A") // Option<vein.Aggregate { count, sum }>
```

For historical point reads, use `db.vertex_as_of(id, revision)?` or `WHERE id=? AS OF REVISION ?`. To stream the newest matching rows, declare the sort field in `Index.descending` and use equality predicates on preceding fields. See [query planning](../../docs/query.md).

Use [incremental watches](../../docs/WATCH.md) for ordered windows (`watch_ranked`), single-hop links (`watch_neighbors`) and exact cosine results (`watch_vectors`). Size the ranked watch budget for all qualifying rows. Use [watch_join](../../docs/JOIN_WATCH.md) for a foreign-key join grouped by a parent field. A native row watch can [acknowledge a checkpoint and resume](../../docs/RESUME.md) while its revision is retained and the store identity matches. Reseed other watches after reopening. Use an ordered change feed when every transition matters.

Use [watch_count_join](../../docs/COUNT_JOIN.md) and
[watch_trails](../../docs/TRAIL_COUNTS.md) for absolute counts. Client
watch modes are `count_join` and `trails`. [poll_together](../../docs/WATCH.md#coordinated-grouped-polls)
advances aligned Blood group subscriptions atomically. For packed vector
search, [.BoundedExact](../../docs/PACKED_BOUNDS.md) can avoid fetching
originals for proven losers. The default stays exhaustive.

In Blood, [search_batch](../../docs/SEARCH_BATCH.md) accepts 1–32 vector-only
queries on one current projection with a shared work budget. Use
`cached_search_batch` for a declared projection. Both preserve the existing
binary64 ordering and counts. Use [certified_cosine](../../docs/CERTIFIED_COSINE.md)
for mathematical ordering and threshold decisions over the original
decoded coordinates. That separate Blood call returns IDs and counts.

Bind both endpoint IDs in a [two-hop count](../../docs/PAIR.md)
to limit work to those neighborhoods. Use `db.pattern_projected` with a
current projection on the same handle. Use `watch_trails` for a count that
advances at commit boundaries. For [dynamic walks](../../docs/dynamic.md),
`refresh_bounded` accepts an expected walk count and a logical overlay cap.
Inspect `last_refresh()` for reread work. [Projection construction](../../docs/WALK-V2.md)
selects an optional temporary directory for well-spread sparse IDs.

Return the middle ID in a bound two-hop MATCH to list shared
neighbors. Use [grouped COUNT(*)](../../docs/GROUP_COUNTS.md) for counts
by a left-side key. Inspect [result.observation](../../docs/QUERY_OBSERVATIONS.md)
in Blood. Opt into [pattern_adaptive](../../docs/BRIDGE.md) for ordered
four-hop trails. For distinct pairs sharing two witnesses, use
[cycle_each](../../docs/CYCLE.md) or its explicit disk variant.
For the in-memory call, compare `plan: .Packed` against Auto under the
caller's actual budgets. Each plan can fit requests that the other rejects.
See the [0.6.0 upgrade notes](../../docs/RELEASE-0.6.0.md) for enum changes.

### Transactions, Savepoints & Optimistic Concurrency
```blood
// Exclusive linear transaction with savepoint
let tx = db.begin()
{
    errdefer { let d = tx.rollback(); d.close_quiet() }
    tx.put_vertex(v1)?
    let sp = tx.savepoint()
    tx.put_vertex(v2)?
    tx.rollback_to(sp)?
}
let db = tx.commit()?

// Overlapping optimistic point transactions (up to 64 per owner)
let ot1 = db.begin_optimistic()?
let ot2 = db.begin_optimistic()?
```

### Deterministic Crash Testing via Blood Effects
```blood
// Swap OS filesystem with deterministic fault-injecting SimFs (zero mocks in engine code)
provide { WitnessDisk } {
    provide { std.sys.SimFs } {
        // Real vein.Database.create / commit / reopen under seeded EIO/ENOSPC/power-cut schedules
    }
}
```

## Multi-Language Bindings (`libvein.so`)

| Language | Import / Header | Entry Pattern |
|---|---|---|
| **Python** | `bindings/vein.py` (`ctypes`, zero deps) | `db = Store("./libvein.so", path); db.create(); with db.connect() as w: ...` |
| **Go** | `github.com/bubbis-poncho/veindb/bindings/go` | `s, _ := vein.Open(path); defer s.Close(); s.Begin(); s.Stage(...); s.Commit()` |
| **Rust** | `bindings/rust` (`crate veindb`) | `let mut s = Session::open(path)?; s.begin()?; s.stage(batch)?; s.commit()?;` |
| **C++17** | `bindings/vein.hpp` (header-only RAII) | `vein::store s(path); auto sess = s.connect();` |
| **C11** | `bindings/vein.h` | `vein_v2_open`, `vein_v2_call` (numeric `vein_status`, `(ptr, len)` slices) |

## Pitfalls & Gotchas

- **Stale read caches:** After committing writes, call `db.refresh_search(mut index)?` before running another `hybrid_sql` / `search_current` against a cached `SearchIndex` (stale indexes are rejected by design).
- **JSON properties:** `Vertex.props` and `Edge.props` must be valid JSON object strings (default `"{}"`).
- **Temporal suffix order:** `VALID AT ... USING (...) AS OF ...` always goes **after** `WHERE`, `ORDER BY`, and `LIMIT`.
- **SQL grammar bounds:** Supports 1 inner equi-`JOIN`, 1 `GROUP BY` key, 1 uncorrelated `IN (SELECT ...)` subquery, and `ROW_NUMBER`/`RANK`/`DENSE_RANK`. For multi-hop graph queries use `MATCH` or `db.walk`/`proj.walk_into`.
- **C ABI scope:** `libvein.so` exposes CRUD, batch/session transactions, optimistic concurrent transactions, cursors, snapshots, and `SELECT`/`MATCH`/`EXPLAIN` queries. Use idle v2 writers for named snapshots, branch preview and merge, hybrid SQL, temporal reads, five live query modes, resumable feeds and agent memory. See `bindings/WORKFLOWS.md` and the installed Python example in `bindings/python/proposal.py`. Use native Blood for direct HNSW configuration and columnar caches.

## Reference Map

- [Record Codec & Types](../../docs/CODEC.md) · [Schemas & Indexes](../../docs/catalog.md) · [Transactions](../../docs/transaction.md)
- [SQL & Historical SQL](../../docs/relational.md) · [Cypher `MATCH`](../../docs/pattern.md) · [Hybrid SQL](../../docs/HYBRID.md)
- [Live & Projected Walks](../../docs/WALK-V2.md) · [Prepared WAL Writes](../../docs/WRITE-V2.md)
- [Branches](../../docs/BRANCHES.md) · [Bitemporal](../../docs/BITEMPORAL.md) · [Reactive](../../docs/LIVE_BOUND.md)
- [Fault Simulation](../../docs/FAULTS.md) · [Bindings Reference](../../bindings/README.md)
