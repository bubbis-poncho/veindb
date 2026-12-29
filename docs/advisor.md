# Workload advisor

Use one in-process Advisor per open handle. It observes successful queries and commits routed through it, and leaves the regular API unchanged. Handles from another database or a later reopen are rejected. The storage report covers the open engine.

```blood
let advisor = vein.Advisor.new(db, 100)
let query = vein.Query.prepare("SELECT id FROM Product WHERE price = ?")?
let answer = advisor.query(mut db, query.bind([.UInt(42)])?, vein.QueryBudget {})?
let policy = vein.AdvicePolicy {}
let advice = advisor.report(mut db, policy)?
```

- Samples include the kind, fields, comparison operators, requested columns, ordering, limit, chosen access path, index name and catalog version. Varying predicate values share a shape. The observer does not retain those values or SQL text. Each sample records calls, total and longest elapsed nanoseconds, candidates examined, matches and rows delivered. Timing wraps db.query after a separate plan and schema lookup.
- New shapes beyond the configured cap increment dropped. Advice suppresses unobserved-index reporting after any drop. A shape limit bounds the number of retained entries, independently of field name sizes.
- Slow and low_yield lists contain zero-based sample positions for the current catalog. Default thresholds are a 10 ms longest execution, or at least three executions examining 1,000 candidates in total with at most one match per four candidates. Scan suggestions use equality fields followed by at most one range field. A suggested index is a hypothesis to measure against the workload.
- Unobserved means no tracked qualifying execution chose the index in this catalog version. Other callers, direct index access and uniqueness constraints can still depend on it. The advisor never automatically drops user indexes.

## Storage diagnostics

A report runs one full read-only scan of logical key/value sizes. Request it deliberately on larger stores. The kv stats include memtable size, snapshot pins, per-level counts and bytes, blob files, torn-WAL bytes and automatic compaction faults.

- Memtable pressure uses an explicit byte threshold. It does not measure total process or host memory.
- The flushed space ratio divides table and blob file sizes by live logical bytes. It is absent while unflushed data remains. Compression, file structure and retained history affect this ratio. It is a signal for inspection, not a physical fragmentation estimate.
- Check compaction is set on any automatic compaction fault, a high level-zero file count or a flushed ratio of at least two. The advisor never triggers compaction automatically.
- Use advisor.commit to measure logical kv sequence advancement per submitted vertex, edge or unlink. This includes work on secondary indexes and journal records. It excludes device traffic, compaction writes and unobserved commits.

## Explicit, reversible tuning

```blood
let budget = vein.MaintenanceBudget {}
if advisor.optimize(mut db, policy, budget)? is .Some(change) {
    let candidate = change.added()
    // Re-measure representative reads and writes here.
    change.undo(mut db, budget)?
}
```

One call can add a single nonunique index on up to eight declared integer, unsigned integer or boolean columns. Restricting automatic choices to bounded scalar keys avoids silently narrowing flexible document values. The default budget allows 10,000 vertices, 100,000 old plus rebuilt secondary index entries and 16 MiB of estimated logical work. Preflight streams all secondary keys and vertices required for the rebuild, stops on excess and checks before publishing a versioned migration. Allocator overhead, device traffic and wall time are separate from logical budgets.

Keep the in-memory change token on the same handle. Undo validates the exact catalog, recomputes costs, and publishes a new migration restoring the original definitions. Intervening data changes survive. Changed catalogs, stale tokens, or insufficient resources cause refusal. After closing the handle, a deliberate schema migration is required instead.

## Measure a new index and reverse an unsuccessful trial

Retain the token returned by `optimize`. Route subsequent reads through the same advisor. The advisor measures the original request shape across all plans in the new catalog version. It counts calls that bypassed the added index as well.

```blood
let report = advisor.review(mut db, change, vein.TrialPolicy {
    min_calls: 10, min_reduction: 0.5, auto_undo: false,
}, budget)?
```

The default review waits for ten calls. It recommends keeping the index when at least one call used it and average examined rows per call fell by at least half. The evidence is logical work. Changing bound values, data and selectivity can affect that comparison. Add the optional limits below to include read latency and logical write costs.

- Collect means the evidence is incomplete. Dropped samples and saturated counters suppress action.
- Keep leaves the index installed. Revert recommends removal and leaves the catalog unchanged.
- With explicit `auto_undo: true`, an unsuccessful trial attempts the same budgeted migration as `change.undo`. Only a successful rollback reports Reverted. A stale catalog or foreign owner fails. A refused budget leaves the index installed.

[The trial regression](../graph/advisor_tests.blood) exercises collection, observed improvement, advice, an insufficient budget, rollback and stale-token refusal.

## Optional measured cost limits

A trial now reports the original and observed mean query time in nanoseconds. It counts mutations submitted through the same advisor since installation and measures their KV operations per mutation. Set max_mean_ns to limit average read time. Set max_operations_per_mutation and min_mutations to bound write fan-out. Each configured limit must pass in addition to the logical read-work check. The advisor waits for sufficient observations and refuses a trial from another observer. Only auto_undo permits a failed trial to change the catalog. See [the workload tests](../graph/advisor_tests.blood). KV operations include journal and index writes. Physical bytes and unobserved writes require separate instrumentation.
