# Live and projected graph walks in V2

Use `db.walk(roots, label, direction, depth, limit)` for current committed edges. Use `db.project(label, direction)` for an immutable in-memory traversal snapshot that survives later edits. Both paths return a breadth-first sequence of `Visit { id, depth }` records in seed and numeric-neighbor order. Each reachable vertex occurs once at minimum depth. The limit includes the unique roots and truncation requires an actual omitted visit.

## Reading live adjacency

The live path keeps a bounded buffer of complete adjacency pages. No setup call or full graph scan is required. Each page covers up to 256 source IDs with the same seven high-order bytes. The engine reads the existing sorted edge index, storing offsets and full-width target IDs. No disk format change is involved. Root membership comes from the live vertex index. Each of up to 64 vertex pages holds a 256-bit membership bitmap. If a scan crosses 64 KiB of vertex values, the engine discards the partial bitmap, remembers the bypass and checks individual keys. The crossing value itself and KV read buffers can exceed the threshold. Each walk computes a fresh visited set.

- Calls with a result limit below 16 use resident pages when available. They perform exact row scans on a miss to preserve early stop for small queries.
- Larger calls may read ahead. A page with more than 4,096 edges, more than 64 KiB of edge values or a malformed key receives a bypass marker. The KV scan reads the crossing value before stopping. The walk then seeks the actual source row and can stop at the result limit. A partial page cannot answer queries.
- A database handle keeps one relation and direction. It drops the generation before lookup on a change of relation, direction or KV sequence, including changes by cascade, branch merge and ID reuse. Pinned snapshots use their own MVCC read path. Explicit projections are independent.
- Up to 64 pages with 32,768 targets in total can be resident. The logical array payload is bounded by 64 × 257 × 4 + 32,768 × 8 = 327,936 bytes. The next insertion over budget replaces the generation. The vertex bitmaps require at most 2,048 additional bytes. Map metadata, allocator slack, the page being built and query output are additional. Applications that alternate labels or update between walks should expect more first-touch reads.

## Building with sparse or dense IDs

A projection keeps sorted 64-bit IDs, 32-bit row offsets and 32-bit target
ordinals. During construction, a destination ID must resolve to an ordinal
for each edge. Use `db.project` for automatic selection or choose the
lookup strategy explicitly.

```blood
let p = db.project_with("Imports", .Out, vein.ProjectionOptions {
    max_bytes: 8 * 1024 * 1024, lookup: .Auto,
})?
let retained = p.bytes()
let temporary = p.build_directory_bytes()
```

The automatic path keeps direct indexing for IDs from zero through
`n-1` and binary search for fewer than 8,192 vertices. For other sets,
the builder removes the shared high bits and samples 128 positions. If
at least 96 distinct prefixes occur, it uses the next 12 bits to narrow
each destination search. Every hit still requires an exact ID match.

`.Binary` disables the directory. Explicit `.Bits8`, `.Bits12` and
`.Bits16` request 1,028, 16,388 and 262,148 temporary bytes respectively
on nonempty, non-dense sets. Even a forced width yields to the budget.
The builder can skip the directory or release it as edge storage grows.
`build_directory_bytes()` records its largest allocation, including a
directory released early. No table survives construction.

`max_bytes` bounds logical array storage including that temporary table.
The final array payload is `12 * vertices + 4 * edges + 4` bytes.
Allocator capacity, the store and traversal scratch are separate. A
projection that fits under `project_bounded` can still be built with the
same limit. Directory selection leaves traversal order, public IDs, the
store format and disk projections unchanged. See the [build comparisons](WAVES-15-17.md).

## Reusing a projection and output

```blood
let p = db.project("Imports", .In)?
let scratch = vein.Scratch.new()
let result = vein.Walk {}
for id in roots {
    p.walk_into(mut scratch, [id], 3, 100, mut result)?
    // Consume result.rows and result.truncated here.
}
```

`Projection.walk_into` replaces its previous output on success and retains vector capacity for later calls. Use `Projection.walk` if an earlier result must remain available. Applications with a fixed result capacity can supply a mutable slice instead.

```blood
let visits = Vec.filled<vein.Visit>(100, vein.Visit { id: 0, depth: 0 })
let count = p.walk_buffer(mut scratch, [0, 1], 3, mut visits.slice_mut(0, 100))?
// Consume visits[0..count.visits] and inspect count.truncated.
```

The slice length sets the limit. A zero-length slice or too many distinct roots yields `InvalidLimit`. Only the returned prefix contains valid rows. For either reusable API, discard output on error.

All three APIs handle arbitrary 64-bit IDs. For dense IDs starting at zero, sorted unique vertex keys guarantee that ordinals equal external IDs, so the output itself can serve as the traversal queue. Projection construction checks all offset boundaries for constant row width. Dense regular graphs of degree one through four use a fixed-width loop chosen once per query. This applies to `walk_buffer` at any capacity and to `walk` and `walk_into` for limits up to 256. Larger owned walks grow on demand and use ordinary CSR offsets. The sparse-ID `walk_buffer` fallback copies the owned result into the supplied slice. The reusable visited array uses two bytes per vertex and clears before its generation stamp wraps.

## Measurements

`scripts/measure ./vein-pilot` checks the same 128 reverse walks and independent visit count as V1. Each trial uses a fresh database. The pilot also compares the live, projected and reusable outputs row for row before timing warmed paths.

| Field | Includes |
|---|---|
| `cold_direct_ns` | First live pass, including adjacency page reads. OS caches may be warm after setup and projection construction. |
| `direct_ns` | Repeated live walks with the bounded page buffer available. |
| `projected_ns` | Immutable projection walks with a newly owned output per query. |
| `reused_ns` | Immutable projection walks reusing both scratch and output. |
| `buffered_ns` | Immutable projection walks writing IDs and depths into a preallocated caller slice. |
| `projection_ns` | Independent construction of the immutable projection. |

Times cover one complete pass. All walks include seed preparation, output production and visit counting. The live path never consumes the explicitly built projection.
