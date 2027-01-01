# `@veindb/bun`

Native [`bun:ffi`](https://bun.sh/docs/api/ffi) bindings for **VeinDB v0.6.0** — an embedded multi-model database (Graph, SQL, Cypher `MATCH`, BM25 lexical search, exact/packed vector search, hybrid search, CoW database branches, bitemporal time-travel, 8 live reactive watch modes, and versioned agent memory) running in-process with zero external daemons.

## Quickstart

```ts
import { VeinDb } from "@veindb/bun";

using db = VeinDb.open("./my-store", { create: true });

// 1. Atomic graph + document write
db.batch({
  vertices: [
    { id: 1, kind: "Note", name: "harbor", props: { title: "Blue Guide", body: "café blue book", tag: "city" } },
  ],
});

// 2. Native BM25 lexical search (ABI v2 op 41) with Equals filters & UTF-8 snippets
const hits = db.lexicalSearch({
  config: {
    kind: "Note",
    options: { fields: [{ name: "title", weight: 2.0 }, { name: "body" }], analyzer: "Unicode", positions: true },
  },
  query: { text: "blue book", mode: "All", phrases: ["blue book"], limit: 5, snippet_bytes: 128 },
  filters: [{ field: "tag", value: "city" }],
});

// 3. Versioned agent memory with supersession & contradiction detection (ops 33–34)
db.remember({ stream: 1000, id: 10, key: "region", body: "Deploy in eu-central-1", source: "adr-2", valid_from: 1 });
const report = db.recall({ stream: 1000, at: 1, text: "Deploy" });
```

## Why VeinDB v0.6.0 in Bun?

Measured on Linux x86-64 (see the [root benchmarks](../../README.md#the-receipts)):

- **Zero-server embedded C ABI v2**: direct in-process `bun:ffi` calls with caller-owned buffers and automatic `VEIN_COPY` (op 13) resizing.
- **Native BM25 lexical search (`op 41`)**: 9.1 ms repeated lookup across 1M documents with phrases, `Equals` filters, and byte-accurate UTF-8 snippet spans.
- **Exact packed vector retrieval (`op 40`)**: `storage: "Packed"` + `policy: { mode: "BoundedExact" }` prunes full record reads while preserving exact cosine results.
- **Live incremental subscriptions (`ops 30–32`)**: 8 reactive watch modes (`rows`, `ranked`, `groups`, `join`, `count_join`, `trails`, `neighbors`, `vectors`) — 32 subscriptions poll 4.64× faster on 1M rows.
- **Git-style CoW branches (`ops 20–27`)**: fork from a named snapshot (`0.186 ms` max), preview hybrid SQL on the branch, inspect `diff`/`compare`, then `merge` or `discard`.

## Native Library Loading (`libvein.so`)

`@veindb/bun` resolves the native shared library in the following order:

1. Explicit `opts.libraryPath` passed to `VeinDb.open(path, { libraryPath })` or `new VeinStore(path, libraryPath)`
2. `VEIN_LIB_PATH` environment variable
3. Package prebuilt path: `prebuilds/<platform>-<arch>/libvein.<ext>` or `<pkg>/libvein.<ext>`
4. Local repository build: `<repo>/libvein.<ext>` or `<cwd>/libvein.<ext>`
5. System dynamic linker search path (`libvein.<ext>` via `LD_LIBRARY_PATH`)

To build `libvein.so` from a VeinDB checkout:

```sh
blood --frozen build vein_abi --release --emit cdylib -o ./libvein.so
VEIN_LIB_PATH="$PWD/libvein.so" bun test bindings/bun/tests/
```

## API Reference

All 41 ABI v2 session operations plus stateless ABI v1 calls are exposed with full TypeScript types:

| Area | Methods on `VeinDb` / `VeinStore` | ABI Ops |
|---|---|---|
| **Lifecycle** | `VeinDb.open(path, opts)`, `close()`, `Symbol.dispose`, `VeinStore` (`create`, `batch`, `get`, `query`, `queryMany`, `connect`) | v1 + `OPEN`, `OPEN_WITH`, `CLOSE` (3) |
| **Transactions & CRUD** | `begin()`, `stage()`, `commit()`, `rollback()`, `transaction(fn)`, `batch()`, `get(id)`, `optimistic()`, `snapshot()`, `reserveWrites(n)`, `appendGroups(groups)` | 4–8, 12, 14–19, 39 |
| **SQL, Cypher & Cursors** | `query(stmt, args)`, `sql(stmt, args)`, `cypher(stmt, args)`, `rows(sql, args, pageSize)` | 9–11 |
| **Lexical Search** | `lexicalSearch({ config, query, filters })` | `VEIN_LEXICAL_SEARCH` (41) |
| **Vector & Hybrid Search** | `vectorSearch({ options, query, policy })`, `hybrid(req, values)` | `VEIN_VECTOR_SEARCH` (40), `VEIN_HYBRID` (28) |
| **Agent Memory** | `remember(memory)`, `recall(query)` | `VEIN_REMEMBER` (33), `VEIN_RECALL` (34) |
| **Branches & History** | `head()`, `nameSnapshot()`, `branch()`, `editBranch()`, `diff()`, `compare()`, `merge()`, `discard()`, `changes()`, `retainFrom()`, `asOf()` | 20–27, 29, 35–36 |
| **Live Watches** | `watch(req, args)` → `VeinWatch` (`initial`, `revision`, `poll(count)`, `close()`, `Symbol.dispose`) | `VEIN_WATCH` (30), `POLL` (31), `UNWATCH` (32) |
| **Storage & Maintenance** | `storageStats()`, `maintain()` | 37–38 |

Errors throw `VeinError` with numeric `.status` and symbolic `.code` matching `enum vein_status` in `bindings/vein.h`.

## Example: OpenCode Memory Plugin

See [`examples/opencode-vein-memory`](../../examples/opencode-vein-memory/README.md) for a ~100-line TypeScript OpenCode plugin using `@veindb/bun` directly for local agent memory and BM25 snippet recall.
