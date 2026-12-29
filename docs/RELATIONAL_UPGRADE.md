# Ranking windows, join probes and cancellation

Prepare a relational statement with `Select.prepare`, bind its positional arguments and run `db.select` or `db.select_until`.

```blood
let statement = vein.Select.prepare("SELECT sku, price, DENSE_RANK() OVER (PARTITION BY dept ORDER BY price DESC) AS position FROM Product WHERE price>=? ORDER BY position")?
let result = db.select_until(statement.bind([.UInt(10)])?, vein.QueryBudget {}, { progress =>
    progress.examined >= 5000 && progress.matched == 0
})?
```

For order keys 9, 9 and 5 in descending order, ROW_NUMBER produces 1, 2, 3. RANK produces 1, 1, 3. DENSE_RANK produces 1, 1, 2. Each partition starts at one. ASC and DESC follow the same scalar order as a simple SELECT, and NULL partition keys group together. Window ordering computes ranks without changing the order of the output. Use a final ORDER BY to sort returned rows.

An inner equality join can probe the right side for up to 64 distinct non-null left keys. All probes must use an ID, a name or an eligible equality prefix containing the joined field. Otherwise the general hash join remains available. Repeated left keys share one probe. Right-side duplicates retain their input order within a matching key. Null equality keys never join.

The progress callback can interrupt source scans, probe planning, join expansion, grouping, window processing and final sorting. Returning true raises `QueryCancelled` with cumulative counters. Examined counts include all input reads. Matched counts are incremented as joined rows are produced, before grouping and LIMIT. No partial result is returned. The existing `db.select` method still works without a callback.

The in-memory executor enforces its logical budgets per relation. For larger ordinary sorts and equijoins use the explicit disk-backed executor. Ranking windows and IN subqueries remain in-memory operations.
