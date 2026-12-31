# Inspecting native query execution

Use the Blood result's `observation` alongside `stats` to see which operator
ran. A prepared query can change strategy as new rows arrive. The observation
describes the execution that produced this result, with no second query or
sample.

```blood
let sql = "SELECT A.g, COUNT(*) AS n FROM A JOIN B ON A.k=B.k GROUP BY A.g"
let result = db.read(sql, [], vein.QueryBudget {})?
let obs = result.observation
if obs.operator == .GroupCount {
    assert obs.examined == result.stats.examined
}
```

| Operator | Distinct keys | Witnesses |
|---|---|---|
| [PairRows](PAIR.md#listing-shared-neighbors) | Eligible middle IDs | Matching two-edge trails |
| [GroupCount](GROUP_COUNTS.md) | Distinct selected non-null right join keys | Left records that have a partner |
| [BridgeProbe](BRIDGE.md) | Candidate middle IDs reached on the left | Retained left and right witness entries |
| BridgeIndex | Same candidate set | Same witness convention, with indexed right lists |
| BridgeEmpty | Left candidates, possibly zero | Entries collected before early termination |
| General | Uninstrumented | Uninstrumented |

For these operators, `examined` tracks actual source work. `stats.matched`
counts answers before LIMIT, including SQL join multiplicity. For example,
10,000 rows on either side with the same key give one right key, 10,000
matched left rows and 100 million pairs. Only the final groups are returned.

`peak_bytes` counts the largest simultaneous logical payload charged to
the selected operator. The pages, records, grouping entries and output cells
included depend on the plan. Follow the operator links above for each
accounting rule. Allocator capacity, storage caches and caller allocations
are outside this number. Use the measured process high-water mark to evaluate
memory on a specific machine.

A fallback of `.Shape` indicates an ineligible request, `.Ordering` a graph
ordering or limit, `.Budget` a resource constraint, and `.Cancellation` a
request for ordinary execution with per-input cancellation. `.None` means
no fallback was recorded. Older operations including scalar counts can
return the default observation. Read their work from `stats`. Zeroes on an
uninstrumented path convey no resource estimate.

The JSON response and C ABI retain their existing fields. The explicit
[cycle API](CYCLE.md) has its own `CycleStats`, including the chosen strategy,
input build time, deduplication and disk usage. Neither surface persists
plans or changes database files.
