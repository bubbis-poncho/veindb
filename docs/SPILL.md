# Disk-backed SQL execution

Use `db.spill_each` when a complete sort, equality join or grouped result would exceed the ordinary in-memory row budget. Pass an unused scratch directory path inside a trusted, writable parent. The query creates it exclusively. Existing paths are rejected before cleanup is armed.

```blood
let sql = "SELECT Sale.id, Price.id, Sale.qty * Price.price AS cost FROM Sale JOIN Price ON Sale.k=Price.k WHERE Sale.qty>=? ORDER BY cost DESC"
let budget = vein.SpillBudget { max_page_rows: 32, max_page_bytes: 65536 }
let report = db.spill_each(path, sql, [.UInt(2)], budget,
    { progress => progress.matched > 10000 },
    { row =>
        // Consume or copy the borrowed row.
        true
    })?
```

The opt-in executor calls the SQL binders and relational planner, uses catalog-aware input access paths and applies predicates before writing intermediate records. It supports the simple SELECT grammar, inner equality joins, checked arithmetic, grouping, COUNT, SUM, MIN, MAX, ordering and LIMIT. Subqueries and window functions use the in-memory executor. Query results stream in order after the blocking phases finish.

The scratch KV store holds duplicate-preserving right-hand join keys, aggregate accumulators and ordered result rows. Input IDs and scratch rows are read in bounded pages. Each matching left row probes the typed key prefix, so NULL never joins and duplicate right keys remain in source order. The order key uses the scalar index encoding, including escaped NULs and exact signed and unsigned ordering. A stable ascending ordinal follows descending keys. A plain SELECT uses the vertex ID for that tie break.

- `max_page_rows` and `max_page_bytes` limit individual read pages. Projected rows, group states, encoded values and keys must each fit one byte limit. A join probe can hold one input page, one right-hand page and individual working rows simultaneously. The limits exclude source record decoding, allocator overhead, the two-slot block cache and the scratch memtable, which is sized between 64 KiB and 2 MiB.
- `max_spill_bytes` caps cumulative logical key and value writes, including accumulator updates. It does not account for WAL framing, tables or compaction overhead. `max_examined` covers both source scans and `max_matches` bounds matching rows before grouping and LIMIT. Oversized work fails with `Error.TooLarge`.
- Return true from the progress callback to raise `QueryCancelled`. Return false from the row callback to end delivery successfully. The report includes output columns, query stats and logical writes. Earlier callback effects remain observable if execution later fails.
- The executor closes the scratch handle and removes its directory on ordinary exit. Errors and cancellation trigger best-effort cleanup. A process kill or filesystem failure can leave disposable data. Keep scratch storage separate from the database directory.
