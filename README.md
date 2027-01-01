<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero-banner-night.png" />
    <img src="assets/hero-banner.png" alt="VeinDB — Yet another database that no-one asked for. Poncho flies toward three constellations shaped like leaves. Built in Blood." width="100%" />
  </picture>
</p>

<p align="center">
  <a href="#30-second-quickstart"><strong>Quickstart</strong></a> &nbsp;·&nbsp;
  <a href="#the-receipts">Benchmarks</a> &nbsp;·&nbsp;
  <a href="bindings/README.md">Bindings</a> &nbsp;·&nbsp;
  <a href="examples/README.md">Examples</a> &nbsp;·&nbsp;
  <a href="#documentation-map">Documentation</a> &nbsp;·&nbsp;
  <a href="https://bubbis-poncho.github.io/veindb/">Website →</a>
</p>

**VeinDB** is an embedded multi-model database written in [Blood](https://github.com/anomalyco/blood).
It runs inside your application, with no background server.

Say you want to find articles about energy, filter them by vector similarity, and keep only authors
within two hops of a collaborator. [One SQL query](#one-engine-every-model) can do all three
against the same snapshot. You can also branch the store, try an edit, and inspect the diff before merging.

> **[v0.6.0 alpha](https://github.com/bubbis-poncho/veindb/releases/tag/v0.6.0)** · One process owns each store on a trusted local filesystem. The disk format can still change.
> See the [current limits](#honest-boundaries-alpha) before using VeinDB with data you need to keep.
>
> **Upgrading from Blood 0.0.25?** Keep your old directories untouched. Rebuild stores and disk projections from source data in fresh directories. The [new `kv` table format](https://github.com/anomalyco/blood/releases/tag/v0.0.26) rejects SST v3 tables with `Error.Corrupt`.

## The Receipts

**VeinDB 0.6.0 · Graph queries and exact vector search.** In Blood,
use the [packed cycle plan](docs/CYCLE.md#packed-execution) to find
distinct pairs that share two witnesses. On the VeinDB file workload
it returned 10,334 ordered pairs in 849.5 µs versus 2,709.9 µs for Auto.
Auto remains the default. See the [release and upgrade guide](docs/RELEASE-0.6.0.md)
for workload limits and compatibility.

**Exact vector retrieval.** Submit up to 32 vector queries in
one [native batch](docs/SEARCH_BATCH.md) and get an ordered answer and
pre-limit match count for each. For applications where rounding can
change a hard cutoff, [certified cosine](docs/CERTIFIED_COSINE.md)
compares the original decoded coordinates and returns ordered IDs.
See the [qualification plan and results](docs/WAVES-21-23.md).

**Live counts.** Ask for [join counts](docs/COUNT_JOIN.md)
or [two-hop trail counts](docs/TRAIL_COUNTS.md) without building the
matching pairs. Follow either count through changes, [poll grouped readers
together](docs/WATCH.md#coordinated-grouped-polls), or opt into
[bounded exact cosine search](docs/PACKED_BOUNDS.md).
See the [assessment, roadmap and measured results](docs/WAVES-12-14.md).

**VeinDB 0.5.0.** [Incremental grouped joins](docs/JOIN_WATCH.md) and
[resumable row watches](docs/RESUME.md) are available. With 1M synthetic
rows, 32 subscriptions polled matching edits 4.64× faster than in 0.4.0.
Replaying the full backlog took slightly longer. See the [measurements
and upgrade guide](docs/RELEASE-0.5.0.md).

**VeinDB 0.4.0.** [Native lexical search](docs/LEXICAL.md) adds explicit
all-word queries, phrases, filters and highlighted excerpts. In a synthetic
test with one million documents, repeated lookups of a word in every
document took 9.1 ms, down from 375.6 ms. The first lookup took 88.4 ms.
See the [measurements and upgrade guide](docs/RELEASE-0.4.0.md).

**VeinDB 0.3.0.** In a 10-million-item preflight, peak worker memory through
a head checkpoint fell from 4.56 GiB to 3.21 GiB against the preceding
Blood 0.0.28 implementation. The checkpoint took 33.82 seconds, down from
48.85 seconds. Small checkpoints can take longer. See the [measurements
and upgrade guide](docs/RELEASE-0.3.0.md).

**VeinDB 0.2.1.** On a branch pinned at the current revision with one million
indexed items, median cold search fell from 687 ms to 99 ms. Worker peak
memory through deletion fell from 508 MiB to 32 MiB. Checkpointing still
requires a full image. See the [paired measurements and limits](docs/RELEASE-0.2.1.md).

**VeinDB 0.2.0.** A two-hour, single-writer run on 10 million indexed items checked
2,335,620 mixed operations, including 467,124 commits. The worker reopened the
store seven times during the run, then verified a full copy. Separate tests
covered 1,000 process interruptions. See the [release measurements and limits](docs/RELEASE-0.2.0.md)
and [qualification guide](docs/QUALIFICATION.md) for hardware, fixture sizes and reproduction steps.

**Blood 0.0.27.** On a three-table fixture with 1,024 records, a batch of 1,024 warm field lookups through `Database.open` took 0.273 ms, down from 7.291 ms on 0.0.25. Mapped reads took about 0.214 ms on both versions. See the [upgrade results and reproduction steps](docs/BLOOD-0.0.27.md) for all 60 pairs, size checks and durability evidence.

**Historical baseline with Blood 0.0.25.** These measurements come from local Linux x86-64 runs of `scripts/v2-trials`, `scripts/profile-check`, `scripts/modularity-check`, `scripts/compare` and `scripts/guest-capacity`. The current workspace uses Blood 0.0.28.

| Metric | Measured Result | Notes & Conditions |
|---|---:|---|
| **Minimal / Standard / Full binary** | **1.38 / 1.53 / 1.93 MiB** | Single library package; **912** LLVM IR exclusions verified by compiler reachability DCE |
| **Mapped field point read (`EV03`)** | **0.158 µs** (158 ns) | 1,024 rows via `open_mapped`; prepared SQL: **0.491 µs**; Python batch ABI: **1.653 µs** |
| **Direct warm graph traversal** | **0.189 ms** | 128 two-root depth-3 walks, 4,096 nodes, 12,288 edges, 8,233 verified visits |
| **Cached projected traversal** | **12.74 µs** (`walk_buffer`) | **14.79 µs** with `walk_into`; **0.335 ms** incremental refresh vs **19.23 ms** full rebuild (**57×**) |
| **Durable synchronized updates** | **5,127 updates/s** | Prepared WAL (`reserve_writes` + `fdatasync`), `strace`-verified sync before ack + `SIGKILL` recovery |
| **Named snapshot latency** | **0.186 ms max** | Slowest snapshot across **134** alternating write/snapshot runs (reopen-verified) |
| **Idle RAM / 64 concurrent txns** | **3.10 MiB** / **4.04 MiB** | Resident RSS for point client / C ABI store with 64 overlapping optimistic transactions open |
| **Larger-than-RAM execution** | **128 MiB in 112 MiB VM** | QEMU Linux guest, **0 swap**: wrote, disk-spilled `ORDER BY`, scrubbed, copied, reopened |
| **Crash & power-cut resilience** | **696 simulated cuts** | Blood algebraic-effect `SimFs` + `WitnessDisk`; **0** lost acknowledged commits + WAL prefix salvage |

> In that baseline, unmapped explicit reads took ~10.4 µs. Plain writes with full `fsync` reached ~2,405/s vs SQLite's 4,948/s. Prepared `reserve_writes` sustained 5,064–5,420 `fdatasync`/s on Linux. See [evidence/README.md](evidence/README.md) for raw logs and exact conditions.

---

## One Engine. Every Model.

The document store supports SQL, Cypher graph traversal, BM25 full-text search, HNSW vectors,
spatial R-trees and columnar analytics. Writable branches, bitemporal queries and reactive
subscriptions share the same transaction history.

### 1. Relational + Full-Text + Vector + Graph in *One* Consistent Query

```blood
let sql = vein.HybridSql.prepare(r#"
    SELECT d.id, a.name, hybrid_score(d) AS score
    FROM Doc d
    JOIN Author a ON d.author = a.id
    WHERE d.price >= 10
      AND text_match(d.text, 'energy')
      AND vector_similarity(d.vec, $v) > 0.8
      AND graph_distance(a, $root) <= 2
    ORDER BY score DESC
    LIMIT 10
"#)?
let hits = db.hybrid_sql(index, sql, args, vein.QueryBudget {})?
```

### 2. Git-Style Writable Database Branches & Bitemporal Time Travel

```blood
db.name_snapshot("q1_close")?
db.branch("what_if_pricing", "q1_close")?
db.edit_branch("what_if_pricing", proposed_changes)?

let delta = db.diff("what_if_pricing")?   // Inspect exact vertex/edge diff
db.merge("what_if_pricing")?              // Or db.drop_reference("what_if_pricing")?

// Historical relational SQL (joins, GROUP BY, RANK) + bitemporal valid-time queries:
let past = db.read(
    "SELECT price FROM Doc VALID AT ? USING (start, end) AS OF q1_close",
    [.Int(12)], vein.QueryBudget {},
)?
```

### 3. Live Reactive Grouped Subscriptions & Reusable Graph Walks

Maintain [counts and sums across a join](docs/JOIN_WATCH.md) with
`watch_join` or the [five client bindings](bindings/WORKFLOWS.md#grouped-joins).
[Native row checkpoints](docs/RESUME.md) support explicit acknowledgment
and restart. See the [Wave 11 assessment](docs/WAVE-11.md) for when
to keep an ordered change feed.

```blood
// Incremental grouped diffs on commit — no full-table rescan on poll
let sub = db.subscribe_bound(
    "SUBSCRIBE SELECT dept, SUM(price) FROM Doc WHERE price >= ? GROUP BY dept",
    [.UInt(10)],
)?
let events = db.poll(mut sub, 16)?

// Reusable zero-allocation projected traversal
let proj = db.project("Imports", .In)?
let scratch = vein.Scratch.new()
let out = vein.Walk {}
proj.walk_into(mut scratch, [42], 3, 100, mut out)?
```

---

## Why Blood? (The Secret Sauce)

VeinDB isn't just "ported to Blood for fun"—Blood's type system solves four classic database-engineering headaches at compile time:

1. **Linear Handles That Cannot Leak:** `vein.Database`, `vein.Transaction`, and `vein.DiskProjection` are `linear struct`s. Forgetting to close a database, leaking a transaction, or touching `db` after `let tx = db.begin()` is a **compile error**, not a runtime corruption bug.
2. **Statically Sandboxed Engine (`caps: [.Fs]`):** `graph/package.blood` grants the engine *only* filesystem access. It is statically impossible for VeinDB to open a network socket, read your environment variables, or spawn a shell.
3. **Deterministic Power-Cut Testing With Zero Mocks:** Production code simply declares `needs { std.sys.Fs }`. Our crash suite wraps real `vein.Database` calls inside Blood's algebraic effect layers—injecting seeded `EIO`, `ENOSPC`, torn writes, and simulated power cuts directly below the storage layer:
   ```blood
   provide { WitnessDisk } {
       provide { std.sys.SimFs } {
           // Real Database.create / commit / copy_to / reopen under deterministic faults
       }
   }
   ```
4. **Compile only the features you call.** The compiler removes unreachable code from the `vein` library. [Modularity checks](docs/MODULARITY.md) inspect emitted LLVM IR for each feature. [Profile builds](profiles/README.md) measure the resulting binaries.

---

## 30-Second Quickstart

Install [Blood 0.0.28](CONTRIBUTING.md#prerequisites) and use a fresh directory for the demo. If you already use Blood's toolchain manager, run `blood toolchain install 0.0.28`.

```sh
git clone https://github.com/bubbis-poncho/veindb.git
cd veindb
blood --version  # Expect blood 0.0.28
blood pkg fetch

# Run the full test suite, typecheck, lint, and build ./vein-pilot
scripts/check

# Try the CLI demo, graph blast-radius walk, and SQL EXPLAIN ANALYZE
run=$(mktemp -d)
./vein-pilot demo "$run/sample"
./vein-pilot impact "$run/sample/graph" src/types.rs
./vein-pilot read "$run/sample/graph" 'EXPLAIN ANALYZE SELECT name FROM RepoFile WHERE id=1'
```

### Preview a change before merging

The [Python wheel](bindings/python/README.md) includes the native library.
[Try a proposal](bindings/python/proposal.py) to edit facts and relationships,
search the proposed state, inspect the diff and observe the merged rows.
The same [session operations](bindings/WORKFLOWS.md) are available from C,
C++17, Go and Rust. [Optional agent memory](docs/MEMORY.md) keeps the source
and revision of each claim, including facts superseded by a later correction.

### Build the Shared Library (`libvein.so`) for C, C++, Python, Go & Rust

```sh
blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so

# Run the Python smoke test (zero external Python dependencies)
run=$(mktemp -d)
python3 -B bindings/smoke.py ./libvein.so "$run/catalog"

# Or verify all 5 languages (C, C++17, Python, Go, Rust) at once
scripts/abi-check
```

<details>
<summary><strong>Python example</strong> (zero-dependency <code>ctypes</code> + concurrent snapshots)</summary>

```python
from tempfile import TemporaryDirectory
from bindings.vein import Store

run = TemporaryDirectory()
db = Store("./libvein.so", f"{run.name}/store")
db.create()

with db.connect() as w:
    w.begin()
    w.stage(
        vertices=[{"id": 1, "kind": "User", "name": "ada", "props": '{"role":"admin"}'}],
        edges=[],
    )
    w.commit()

    # Detached concurrent reader snapshot
    with w.snapshot() as r:
        print(r.query("SELECT name FROM User WHERE id = ?", [1]))
```

</details>

<details>
<summary><strong>Blood native embed example</strong> (linear handle + <code>errdefer</code>)</summary>

```blood
let db = vein.Database.create(path)?
{
    errdefer db.close_quiet()
    db.reserve_writes(2097152)?
    db.commit(vein.Batch {
        vertices: [
            vein.Vertex { id: 1, kind: "File", name: "main.blood" },
            vein.Vertex { id: 2, kind: "File", name: "lib.blood" },
        ],
        edges: [vein.Edge { src: 1, dst: 2, label: "Imports" }],
    })?
    let impacted = db.walk([2], "Imports", .In, 3, 100)?
}
db.close()?
```

</details>

<details>
<summary><strong>Go, Rust, C++17, and C11 bindings</strong></summary>

See [bindings/README.md](bindings/README.md) and runnable smoke clients in:
- C11: [bindings/vein.h](bindings/vein.h) · [bindings/smoke.c](bindings/smoke.c)
- C++17 (header-only RAII): [bindings/vein.hpp](bindings/vein.hpp) · [bindings/smoke.cpp](bindings/smoke.cpp)
- Go (`cgo`): [bindings/go/vein.go](bindings/go/vein.go) · [bindings/go/vein_test.go](bindings/go/vein_test.go)
- Rust (`veindb` crate): [bindings/rust/src/lib.rs](bindings/rust/src/lib.rs) · [bindings/rust/src/main.rs](bindings/rust/src/main.rs)

</details>

### Try VeinDB With Your Coding Agent

VeinDB ships with a first-class agent skill at [skills/veindb/SKILL.md](skills/veindb/SKILL.md) and contributor guide at [AGENTS.md](AGENTS.md). Paste this into Claude Code, OpenCode, Cursor, or Antigravity:

```text
Set up Blood from https://github.com/anomalyco/blood and VeinDB from https://github.com/bubbis-poncho/veindb, read skills/veindb/SKILL.md, and build a local app with hybrid search and copy-on-write database branches.
```

---

## Three Real Apps Built With VeinDB

All three live in [`examples/`](examples/README.md) as workspace members (keeping `graph/`'s `caps: [.Fs]` sandbox and `profiles/` binary size gates pure):

| Example App | What It Does | VeinDB + Blood Superpowers Used |
|---|---|---|
| [**`examples/agent-brain`**](examples/agent-brain/README.md) | **Local AI Agent Memory & Codebase MCP Server** — plug straight into Claude Code, OpenCode, Cursor, or Antigravity over stdio MCP | Stdio MCP JSON-RPC 2.0, 1-query Hybrid SQL (`BM25 + HNSW + Graph`), **Agent Sandbox Branches** (`branch`/`diff`/`merge` before mutating main memory), Bitemporal recall (`VALID AT ... AS OF`) |
| [**`examples/web-explorer`**](examples/web-explorer/README.md) | **Single-Binary Hybrid Web Explorer & Playground** — zero Node, zero Docker, zero external DB; one Blood executable serving a live browser UI | Pure-`std` `std.sys.Net` HTTP server, live SQL / Cypher `MATCH` / Hybrid SQL runner, 2D Spatial R-tree + Interval bitmap canvas, visual `EXPLAIN ANALYZE`, interactive Branch & Diff UI |
| [**`examples/sbom-radar`**](examples/sbom-radar/README.md) | **Supply-Chain CVE Blast-Radius & Patch Time-Machine** — parses real lockfiles (`package.lock`, `Cargo.lock`, `go.mod`) to trace zero-day exposure | V2 `walk_into` + Cypher `MATCH` transitive blast radius, Bitemporal breach-window audit (`VALID AT ... AS OF` + V2 Historical SQL), CoW patch-preview branches, live `SUBSCRIBE` team risk budgets |

```sh
blood --frozen run agent_brain.main -- --demo "$(mktemp -d)/brain"
blood --frozen run sbom_radar.main -- demo "$(mktemp -d)/sbom"
blood --frozen run web_explorer.main -- --db "$(mktemp -d)/atlas" --port 8080
```

---

## Documentation Map

| Topic | Guide |
|---|---|
| Binary codec (`EV04`, `EV03`), typed scalars & schemas | [docs/CODEC.md](docs/CODEC.md) · [docs/catalog.md](docs/catalog.md) |
| MVCC, savepoints & 64 optimistic concurrent txns | [docs/transaction.md](docs/transaction.md) · [docs/WRITE-V2.md](docs/WRITE-V2.md) |
| SQL, historical SQL (`AS OF`), Cypher `MATCH` & spill | [docs/query.md](docs/query.md) · [docs/relational.md](docs/relational.md) · [docs/pattern.md](docs/pattern.md) · [docs/SPILL.md](docs/SPILL.md) |
| Shared neighbors, incremental counts and sparse projection builds | [Two-endpoint queries](docs/PAIR.md) · [Waves 15–17 evaluation](docs/WAVES-15-17.md) |
| Exact vector retrieval | [Batch requests](docs/SEARCH_BATCH.md) · [Certified cosine](docs/CERTIFIED_COSINE.md) · [Waves 21–23](docs/WAVES-21-23.md) |
| Join and graph execution | [Grouped counts](docs/GROUP_COUNTS.md) · [Four-hop rows](docs/BRIDGE.md) · [Distinct cycles](docs/CYCLE.md) · [Plan observations](docs/QUERY_OBSERVATIONS.md) · [Waves 18–20](docs/WAVES-18-20.md) |
| Packed distinct pairs and source/test discovery | [Opt-in plan](docs/CYCLE.md#packed-execution) · [Three conditions](docs/JOIN-SIX.md) · [Waves 24–26](docs/WAVES-24-26.md) |
| Live adjacency pages, reusable walks & disk projections | [docs/WALK-V2.md](docs/WALK-V2.md) · [docs/dynamic.md](docs/dynamic.md) · [docs/DISK.md](docs/DISK.md) |
| Optional Blood lexical search, phrases, filters and excerpts | [docs/LEXICAL.md](docs/LEXICAL.md) · [Standalone examples](lexical/DEMO.md) · [Assessment](docs/WAVE-10.md) |
| BM25 postings, HNSW/adaptive vectors, R-tree & Hybrid SQL | [docs/POSTINGS.md](docs/POSTINGS.md) · [docs/SEARCH.md](docs/SEARCH.md) · [docs/FILTERS.md](docs/FILTERS.md) · [docs/HYBRID.md](docs/HYBRID.md) |
| Storage budgets, scale benchmarks and optional agent memory | [docs/STORAGE.md](docs/STORAGE.md) · [docs/SCALE.md](docs/SCALE.md) · [docs/MEMORY.md](docs/MEMORY.md) |
| Branches, bitemporal SQL, differential backups & retention | [docs/history.md](docs/history.md) · [docs/BRANCHES.md](docs/BRANCHES.md) · [docs/BITEMPORAL.md](docs/BITEMPORAL.md) |
| Columnar analytics, `SUBSCRIBE`, `RowWatch` & self-tuning | [docs/COLUMNAR.md](docs/COLUMNAR.md) · [docs/LIVE_BOUND.md](docs/LIVE_BOUND.md) · [docs/WATCH.md](docs/WATCH.md) · [docs/advisor.md](docs/advisor.md) |
| Fault simulation, WAL salvage, scrubbing & bounded copies | [docs/FAULTS.md](docs/FAULTS.md) · [docs/SALVAGE.md](docs/SALVAGE.md) · [docs/SCRUB.md](docs/SCRUB.md) · [docs/copy.md](docs/copy.md) |
| Modularity profiles & C/C++/Py/Go/Rust bindings | [profiles/FEATURES.md](profiles/FEATURES.md) · [docs/MODULARITY.md](docs/MODULARITY.md) · [bindings/README.md](bindings/README.md) |

---

## Honest Boundaries (Alpha)

VeinDB is experimental and built on pre-alpha Blood `0.0.28`. Know the sharp edges before using it:

- **Single-process store ownership:** One application owns each directory on a trusted local filesystem. No network server, replication, or clustering (by design).
- **Pre-1.0 disk format** — New stores use `vein/4` for revision-stamped primary records and indexed history. Rebuild `vein/2` and `vein/3` data in a fresh directory. Preserve the original store with its matching binary until you verify the new one. See [history](docs/history.md).
- **No encryption at rest yet:** `xxh64` protects against accidental corruption, not adversarial tampering. See [SECURITY.md](SECURITY.md).
- **Bounded SQL & C ABI surface:** SQL covers 1 inner equi-`JOIN`, 1 `GROUP BY` key, rank windows, and uncorrelated `IN` subqueries. `libvein.so` currently targets Linux (`pthreads` for ABI v2 sessions) and exposes CRUD, transactions, optimistic concurrency, cursors, snapshots, and [branch, hybrid, temporal, memory and subscription operations](bindings/WORKFLOWS.md).
- **Hardware qualification:** [Fault tests](docs/FAULTS.md) cover simulated power cuts and process termination. Physical power-loss testing remains open.

---

## Contributing & License

Contributions, benchmarks, bindings PRs, and weird example apps are welcome—read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

Dual-licensed under [**MIT**](LICENSE-MIT) or [**Apache-2.0**](LICENSE-APACHE), at your option.

Meet Poncho on the [Daylight](https://bubbis-poncho.github.io/veindb/?theme=day), [Night](https://bubbis-poncho.github.io/veindb/?theme=night) or [Blood](https://bubbis-poncho.github.io/veindb/?theme=blood) version of the site. [Download the artwork](assets/README.md).

<sub>If VeinDB saved you a daemon, taught you something cool about Blood, or made you laugh—drop a ⭐ on <a href="https://github.com/bubbis-poncho/veindb">bubbis-poncho/veindb</a>.</sub>
