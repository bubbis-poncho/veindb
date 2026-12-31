# Incremental subscriptions

[Grouped joins](JOIN_WATCH.md) maintain counts and optional sums when
either source changes. [Native row checkpoints](RESUME.md) let applications
acknowledge a delivered page and resume a row watch after reopening.

For scalar results use [COUNT(*) over one equijoin](COUNT_JOIN.md) or
[a pair of directed edges](TRAIL_COUNTS.md). Both watches publish an
absolute unsigned count at the delivered revision.

## Shared journal reads

Independent watches on one database handle reuse decoded revisions. The
handle keeps at most 64 slots with a 4 MiB logical payload budget. Slot
collisions replace entries. Capacity pressure can evict the entire cache.
Schema revisions and oversized events bypass it. Successful retention
releases all entries. No commit populates the cache.

Group watches can also reuse valid projected keys and signed amounts
when the kind and fields match. Each reader evaluates its own predicates.
Each poll independently checks its owner, retention floor, revision and
work budget. A miss or an eviction reads the journal again. Lagging readers
can miss every slot. Allow for the cache in addition to materialized views,
a decoded revision, scratch space and allocator overhead.

## Grouped totals

Use `subscribe_budget` to maintain each group's count and signed sum within
an explicit work and memory budget. Parameters are bound once.

```blood
let sql = "SUBSCRIBE SELECT sku, SUM(price) FROM Product WHERE active=? GROUP BY sku"
let groups = db.subscribe_budget(sql, [.Bool(true)], vein.QueryBudget {
    max_examined: 100000, max_buffered_rows: 5000, max_bytes: 1048576,
})?
let initial = groups.total("blue")
let changes = db.poll(mut groups, 16)?
let bytes = groups.logical_bytes()
```

Group arithmetic allows intermediate totals outside signed 64-bit range.
Only the final sum must fit. Ordinary and spilled SQL SUM use the same
range rule. A temporary wide value can require extra query or spill bytes.

Each difference has a text key and optional `before` and `after` totals.
The last record leaving a group removes that group. A poll coalesces
multiple edits to a record, so a change restored to the original totals
within one page produces no output.

- `max_examined` charges every vertex during the initial scan, including
  other kinds and filtered rows. Each poll starts with a fresh allowance.
  Every vertex write and removal counts, including overwritten versions.
  Polling validates all contributions while keeping the final value for
  each touched ID. It decodes one journal revision at a time.
- `max_buffered_rows` bounds matching source rows. Each such row costs 16
  bytes for its ID and amount plus the UTF-8 bytes of its group key. Each
  distinct group adds 16 bytes for count and sum plus another copy of the
  key. `max_bytes` bounds that total. The logical charge excludes temporary
  journal decoding, staged differences, maps and bound arguments.
- Budget failure returns `TooLarge` without changing the cursor, totals
  or logical byte count. Retry a smaller page for excess work. Reseed
  with a larger allowance when a single revision or the final materialized
  state cannot fit. `subscribe` and `subscribe_bound` retain their unlimited
  work and state budgets.

## Unordered rows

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
- A zero commit count fails. A failed poll leaves both cursor and rows unchanged. Retry a smaller page for excessive work, or reseed with a larger budget if a single commit or result exceeds a limit. A watch belongs to its original open database handle. Reopening requires a fresh watch unless you saved a valid [row checkpoint](RESUME.md). Switching stores or retaining history past the cursor requires a new seed.

## Ordered windows

Use `watch_ranked` for a single-kind query with an explicit order and a positive finite limit. Bind parameters before seeding.

```blood
let q = vein.Query.prepare("SELECT sku FROM Product WHERE active=true ORDER BY price DESC LIMIT 10")?
let w = db.watch_ranked(q, vein.QueryBudget { max_buffered_rows: 50000 })?
let changes = db.poll_ranked(mut w, 16)?
let ids = w.ids()
```

The watch keeps the matching rows, including candidates outside the visible window. Size the row budget for **all matches**. Each retained row adds one hidden sort cell to the ordinary row charge. The initial query omits ordering and the limit. The watch then maintains an indexed binary heap. A poll updates only changed entries and extracts the first K IDs, with ascending ID as the tie breaker. This costs O((changed + K) log N) heap work for N matches. It never needs a database scan to fill a vacancy.

`ids()` follows query order. `row(id)` exposes only visible projected cells. Deltas are in ascending ID order and include the old and new zero-based ranks as well as both optional rows. An unprojected sort key can change a rank without changing the displayed row. A missing rank means the ID was outside that window.

## Graph neighbors

```blood
let links = db.watch_neighbors(42, "Imports", .Out, vein.QueryBudget {})?
let delta = db.poll_neighbors(mut links, 16)?
```

This tracks one hop for a fixed label and direction. The seed reads only that adjacency prefix. Polls inspect edge edits and vertex deletions, including implicit cascade removals. Changing an edge property alone leaves membership unchanged. The watch can follow an absent root through creation, deletion and recreation. `ids()` is unordered. The `added` and `removed` lists are sorted and coalesced per page. Each member costs eight logical bytes. Work charges each seeded edge, then each edge write, unlink and vertex deletion per poll.

## Live vector results

```blood
let q = vein.SearchQuery { vector: [1.0, 0.0], limit: 5 }
let live = db.watch_vectors(index, q, vein.QueryBudget {})?
let delta = db.poll_vectors(mut live, 16)?
let hits = live.hits()
```

With no existing index, use `db.watch_vector_field(options, q, budget)`. It scores the stored field without building a search index. A fixed ID restriction probes only the distinct requested IDs. Without a restriction every visited vertex counts against the seeding budget. On updates to a previously qualifying vector, a historical point read compares the vector field at the delivered revision. A metadata edit with unchanged vector JSON needs no cosine or heap repair.

Alternatively, start from a current search index. The watch scores exact cosine queries with optional fixed ID restrictions and thresholds, using the index's full or packed representation. It rejects text queries and nonzero `ef`. Only the normalized query and per-ID scores are needed after seeding. A page scores at most the last version of each eligible edited ID. `changed` reports sorted IDs that entered, left, moved or changed score. `cosines` counts scores computed during that page. Read the updated window with `hits()`.

Each qualifying score and ID costs 16 logical bytes. Every distinct ID in a fixed restriction costs an additional eight bytes, including IDs absent when the watch starts. The seed bounds the candidate count and optional input ID list by `max_examined`. Polls charge vertex edits including overwritten versions. As with row watches, budgets exclude input query storage, journal decoding and container overhead.

Group watches leave the total untouched when the final grouping key and amount match the earlier contribution. Ranked consumers can use `row_at(rank)` to read a visible row by zero-based rank.

All watches and subscriptions are handle-bound. Each successful page advances its revision, including pages that change nothing visible. On error the cursor and materialized state remain intact. Use `db.changes(after, limit)` with a saved revision for a durable change feed across reopens. If retention overtakes the cursor, reseed from current state.

## Coordinated grouped polls

For grouped subscribers at the same revision on one handle, use a single
coalesced page for all readers. A backlog can be longer than the 64-entry
cache. Keep the original page size when the application observes deltas
at specific page boundaries.

```blood
let sql = "SUBSCRIBE SELECT sku, SUM(price) FROM Product WHERE price >= ? GROUP BY sku"
let readers: Vec<vein.Subscription> = [db.subscribe_bound(sql,[.UInt(5)])?, db.subscribe_bound(sql,[.UInt(50)])?]
let pages = db.poll_together(mut readers, 128)?
```

The outer vector follows reader order. Each inner vector matches a single
independent poll through the same revision. Each revision is read once
and each subscription validates its own filters, work budget and state
limits. Publication waits for every reader to succeed. A bad input,
overflow, exceeded limit or expired cursor leaves all subscriptions
unchanged. Zero commits and empty cohorts return InvalidLimit. Foreign
or misaligned readers return Conflict. Poll lagging readers separately
before joining them. A failing reader can be removed and retried alone.

Allow space for all retained states, staged edits and output pages at
once, plus one shared set of touched IDs and one decoded revision.
A single slow reader can delay the whole group. Use independent polls for
unrelated delivery schedules and the change feed for every transition.
