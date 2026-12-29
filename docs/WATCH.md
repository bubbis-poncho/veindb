# Incremental row subscriptions

Use a row watch for an unordered, single-kind result with a stable identity per source vertex. A grouped count and sum uses `db.subscribe` and `db.poll` separately.

```blood
let query = vein.Query.prepare("SELECT sku, price FROM Product WHERE price >= ?")?.bind([.UInt(100)])?
let budget = vein.QueryBudget { max_buffered_rows: 500, max_bytes: 1048576, max_examined: 10000 }
let watch = db.watch(query, budget)?
let initial = watch.row(42)
// After the application commits more writes, consume up to 16 revisions.
let changes = db.poll_rows(mut watch, 16)?
let cursor = watch.revision()
```

The initial query uses the ordinary planner, predicates and scalar projections. Bind every parameter before creating the watch. Ordering and a finite limit are unsupported. Each projected row is keyed by its source ID even when rows have identical values or the projection omits `id`. Use `columns()` for projected names, `ids()` for the unordered current IDs and `row(id)` for that ID’s optional cells.

Each poll returns `Vec<RowDifference>` in ascending ID order. A difference has an `id` and optional projected cell vectors `before` and `after`. An absent `before` means a row entered the result. An absent `after` means a row left. Both present indicate an update. Each ID appears at most once per page. Equal endpoints produce no difference, even across a delete and recreate. The cursor advances across changes to unprojected values, other kinds, edges and schema, including pages that return no differences.

## Bounds and recovery

- `max_buffered_rows` and `max_bytes` apply to each materialized state. `logical_bytes()` counts 32 bytes per projected cell, one additional 32-byte source ID per row, and UTF-8 bytes for projected text. Each side of the change set is a subset of a bounded state. Replacing all rows may produce up to twice the row limit in distinct inserted and removed IDs.
- `max_examined` limits the initial query and, independently, the number of vertex writes and removals visited per poll, including repeated edits. The watch reads complete journal revisions newest first within the requested page, evaluating only the final version of each touched ID. It keeps temporary IDs bounded by this work limit and decodes one journal revision at a time. Logical row budgets exclude the journal decoder, ID sets, query and container overhead.
- A zero commit count fails. A failed poll leaves both cursor and rows unchanged. Retry a smaller page for excessive work, or reseed with a larger budget if a single commit or result exceeds a limit. A watch belongs to its original open database handle. Reopening the database, switching stores or retaining history past the cursor requires a fresh watch.
