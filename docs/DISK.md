# Standalone disk projection

`Database.project_disk` exports the topology of one edge label in one direction to a fresh directory. Pick a disposable path separate from the source database. Every vertex is represented, including isolated vertices. Vertex and edge properties stay in the source.

```blood
let copy = db.project_disk(copy_path, "Imports", .Out)?
let revision = copy.revision()
copy.close()?

// The source can change or close before this step.
let graph = vein.DiskProjection.open(copy_path)?
defer graph.close_quiet()
let counts = graph.verify()?
let reached = graph.walk([42], 3, 1000)?
```

The projection has a single linear owner. Its public API is immutable. Opening and closing it uses the usual KV lifecycle, which may write storage metadata. Use a writable directory and close the handle before removing it. Rebuild at another fresh path to capture a newer source revision. An existing destination is always refused.

## Traversal and integrity

- `label()`, `direction()` and `revision()` describe the captured relation and source journal position. `counts()` reports all vertices and the selected edges.
- `walk(roots, depth, limit)` returns owned breadth-first visits. Root order breaks ties first, then ascending target IDs. The positive limit includes distinct roots. Truncation means at least one reachable vertex was omitted. Duplicate roots and cycles are ignored, and missing roots are errors.
- Each traversal checks visited degrees, packed chunk lengths, checksums, target membership and increasing IDs. Traversal stops at the depth or result bound. Use `verify()` to inspect all rows and reconcile totals, including unreachable components. Opening checks the completion record and stored key count. Checksums detect accidental damage and provide no authentication.

## Storage and resource bounds

The builder scans ordered vertex and edge keys in pages of 512, keeping only IDs from each page. It writes degrees in vertex records and packs up to 256 big-endian target IDs per chunk. A chunk can cross a page boundary. Both degree and chunk checksums cover their storage key. Endpoint membership uses KV lookups. A final stable `EP01` metadata record is written only after the adjacency data has flushed. If a build fails before this step, the partial directory has no completion record and cannot be opened as a projection.

A walk retains its result, a visited set bounded by the result limit plus one ID, and a single packed chunk at a time. KV buffers and the block cache consume additional space. Small graphs that fit comfortably in memory can use `db.project`. Use `db.dynamic_project` to refresh a projection from live updates.
