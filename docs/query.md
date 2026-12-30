# Embedded query API

A query selects a single vertex kind and runs in the caller's process. Native plans and prepared SQL feed the same executor. Bindings are values, never interpolated SQL. The prepared query can be reused.

```blood
let statement = vein.Query.prepare("SELECT id, name, score FROM Product WHERE score >= ? AND active = TRUE ORDER BY score DESC LIMIT 10")?
let q = statement.bind([.UInt(40)])?
let plan = db.explain(q)?
let result = db.query(q, vein.QueryBudget {})?
```

The same native request uses structured predicates and typed values.

```blood
let q = vein.Query {
    kind: "Product",
    columns: ["id", "name", "score"],
    predicates: [
        vein.Predicate { field: "score", op: .Ge, value: .UInt(40) },
        vein.Predicate { field: "active", op: .Eq, value: .Bool(true) },
    ],
    order_by: "score", descending: true, limit: 10,
}
let stats = db.query_each(q, vein.QueryBudget {}, { cells =>
    // Process this borrowed row now. Return false to stop delivery.
    true
})?
```

## Syntax and values

- `SELECT *` returns the metadata fields `id, kind, name, props` in that order. A comma-separated field list requests specific metadata or top-level JSON properties. Use `props.name` for the property named name. The metadata field props returns the original JSON string.
- `FROM Kind` is required. Keywords accept either case. Identifiers preserve case and use ASCII letters, digits and underscore, beginning with a letter or underscore.
- Optional `WHERE` uses AND between comparisons. Operators are `=`, `!=`, `<>`, `<`, `<=`, `>`, `>=`, `IS NULL` and `IS NOT NULL`. Values include positional `?`, single-quoted UTF-8 strings (double the quote to escape it), integers, TRUE, FALSE and NULL.
- Optional `ORDER BY field [ASC|DESC]` uses one sort key. Ties use ascending vertex ID. Ascending type order is null, boolean, integer, text. Text order is bytewise. Without ORDER BY, the chosen access path determines row order.
- Optional `LIMIT` accepts a nonnegative literal integer. A single trailing semicolon is accepted. Additional statements and unsupported clauses fail preparation.
- Missing and explicit null properties both produce Null. Ordinary comparisons with null or between unlike types do not match. Signed and unsigned integer comparisons are exact. Positive integers in JSON become UInt. Negative integers become Int. Direct selection of an array, object or nonintegral property is unsupported. Request props to retrieve the original JSON instead.

## Planning and budgets

Call `q.explain()` **after binding** to see primary ID lookup, unique kind and name lookup or a scan. Empty names are unindexed. Every lookup still checks the requested kind and every predicate. Result stats report the access path, records examined, records matched, rows returned and whether the callback stopped delivery. Early limits produce counts for work actually performed.

Use `db.explain(q)?` for the catalog-aware path. Exact unique probes take priority. For competing paths it keeps up to eight widest equality prefixes and samples up to 32 index keys per range, without loading vertices. A capped estimate is a lower bound. For paths that already supply the requested order, the planner discounts estimated work by the limit. Residual filters can require more work. Execution rechecks every predicate. `EXPLAIN SELECT` and `EXPLAIN ANALYZE SELECT` through `db.read` report the path, index, execution flag, work counts, estimates and ordering. The latter runs the statement.

| Ordering | Execution |
| --- | --- |
| Unordered | Stream rows in access path order. |
| Source | Stream the requested order from a point lookup, ascending vertex IDs or compatible secondary index. |
| TopK | Keep at most LIMIT candidates in a heap. Examine the full input, then sort the retained rows before delivery. |
| Sort | Buffer and sort all matches for an unsupported order without a finite limit. |

A scalar secondary index can serve `ORDER BY` on its final key when the direction matches and all preceding components have equality predicates. A range, `IS NOT NULL` or required schema column must guarantee that the final component is present and non-null. A partial index also requires the matching condition. When every component is fixed, rows already follow ascending ID order. The opposite direction uses TopK or Sort to preserve ascending IDs within ties.

For a newest-first timeline, list the fields to reverse in `descending`. This example reverses only the final field. The planner can stop after the requested number of rows pass the remaining filters.

```blood
let ix = vein.Index { name: "latest", kind: "Memory", fields: ["project", "created_at"], descending: ["created_at"] }
db.migrate(vein.Catalog { version: 1, indexes: [ix] })?
let q = vein.Query.prepare("SELECT id FROM Memory WHERE project=? AND created_at IS NOT NULL ORDER BY created_at DESC LIMIT 20")?.bind([.Text("notes")])?
let path = db.explain(q)?
```

`index_range` continues to use logical lower-inclusive, upper-exclusive bounds. Its output follows the declared index direction. A full equality prefix still returns IDs in ascending order. Direction applies only to scalar indexes.

The default QueryBudget permits 1,000,000 candidates, 10,000 buffered rows and 64 MiB of logical values. Each projected cell and retained sort key costs 32 bytes plus UTF-8 text length. Streaming charges cumulative projected output. TopK charges the current heap, releasing evicted rows before charging replacements. These limits exclude input records, allocator overhead and callback-owned objects. Exceeding a budget fails with TooLarge.

A cursor via `query_each` stops storage iteration at LIMIT or callback cancellation in Unordered and Source modes. A callback can have received earlier rows when a later row fails. Use `query` to collect all rows when callers require one complete result.

`db.read(sql, args, budget)` dispatches single-source SELECT, [relational SELECT](relational.md), [MATCH](pattern.md) and [historical reads](BITEMPORAL.md). Prepared [hybrid SQL](HYBRID.md) takes a search index and explicit graph options. Write through the native API or the C ABI batch operation. SQL DML is outside this grammar.

## Cooperative cancellation

Use `db.query_until` for a complete result or `db.query_each_until` for streaming. Both accept a native or bound single-source `Query`. The cancellation callback receives a copy of the current `QueryStats` and returns true to interrupt work. This example stops a sparse scan after 1,000 candidates if none have matched.

```blood
let statement = vein.Query.prepare("SELECT id FROM Product WHERE price >= ? ORDER BY price DESC LIMIT 10")?
let q = statement.bind([.UInt(40)])?
let result = db.query_until(q, vein.QueryBudget {}, { progress =>
    progress.examined >= 1000 && progress.matched == 0
})?
```

The executor checks after planning, between candidates including filtered rows, every 64 comparisons during a buffered sort and before each buffered delivery. A cancellation request cannot interrupt an in-progress KV read, planner probe or application callback. A secondary scan may prefetch up to 64 candidate IDs. Progress counters may repeat while sorting.

Cancellation raises `vein.QueryCancelled { stats }` with the last work counters. `query_until` discards its partial result. For `db.query_each_until(q, budget, cancel, each)`, any earlier effects of the row callback remain. Returning false from `each` still ends successfully with `stopped` set. A budget violation still raises `Error.TooLarge`. The prepared query can be reused after interruption.

## Reproducing selective queries

Run `scripts/check` to build the release pilot, then `scripts/selective` to create a disposable 100,000-row store. Each row has identical indexed and unindexed timestamps. The pilot checks that both newest-first queries agree and enforces a 20-row examination budget on the indexed query. It also checks a 100-ID vector restriction, the hybrid plan, a point read at a pinned revision, a single-record branch merge and the resulting live updates. The output counts work performed. It does not measure elapsed time.
