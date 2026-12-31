# Filtered grouped subscriptions

Use `subscribe_bound` to materialize a grouped sum and count for rows matching a fixed predicate. Positional parameters are bound once in SQL order. A value containing quotes or SQL syntax is still treated as data.

```blood
let sql = "SUBSCRIBE SELECT sku, SUM(price) FROM Product WHERE active=? AND price>=? GROUP BY sku"
let s = db.subscribe_bound(sql, [.Bool(true), .Int(5)])?
let initial = s.total("book")
// Poll at most 16 whole revisions after subsequent commits.
let differences = db.poll(mut s, 16)?
let cursor = s.revision()
```

The two projections must be the text group key and a sum of signed 64-bit amounts. The grouped key must match the first projection. Use the same scalar comparisons, AND, IS NULL and IS NOT NULL as a prepared single-kind SELECT. Use [watch_join](JOIN_WATCH.md) for a grouped foreign-key join. This single-source API rejects joins, subqueries, ordering and finite limits. The original `db.subscribe(sql)` continues to accept unfiltered statements only.

The initial scan and subsequent journal updates evaluate the same bound filters before reading the group key and amount. A row entering or leaving the filter, changing groups or being deleted updates the affected totals. A poll coalesces changes across the page, omitting groups with equal before and after totals. Validation or arithmetic failures leave the cursor and totals unchanged. After a reopen or expiration of retained history, create a new subscription.
