# Exact counts over equijoins

Use a global `COUNT(*)` when the caller only needs the size of an inner
equality join. Each non-NULL matching pair contributes one, including
duplicate keys on both sides. A missing property behaves as NULL. The same
SQL key rules apply to both sides, so text `"1"`, integer `1` and Boolean
`true` remain distinct. Empty joins produce a single row containing zero.

```blood
let query = vein.Select.prepare("SELECT COUNT(*) AS n FROM Invoice JOIN Receipt ON Invoice.code=Receipt.code WHERE Invoice.active=? AND Receipt.confirmed=?")?
let stmt = query.bind([.Bool(true), .Bool(true)])?
let budget = vein.QueryBudget { max_buffered_rows: 20000 }
let result = db.select(stmt, budget)?
let image = db.as_of(revision)?
let previous = image.select(stmt, budget)?
```

## Current and historical SQL

For this shape, the executor counts right-side frequencies by encoded key
and adds the frequency for each left row. With 10,000 rows on each side
sharing one key it computes 100 million matches while retaining two inputs
and a single frequency entry. The count is checked against the unsigned
64-bit range. `stats.matched` is the logical number of joined pairs and
`stats.returned` is one. The examined counter and left plan still describe
the source access paths. Historical queries read both sides from one view.

A source record that passes its filters must have a scalar, NULL or missing
join key. Validation happens during projection, even if a key has no partner.
For example, scanning an array-valued key on the right fails with
`InvalidRecord`. Live indexed probes only validate the selected records and
can skip the right side entirely when the left input has no non-NULL keys.
The watch seed examines both kinds, including unmatched records.

The scalar shortcut accepts one equality join over distinct kinds and a
single `COUNT(*)` term with an optional alias and bound source filters.
[Left-group counts](GROUP_COUNTS.md) use a separate operator that supports
ordering and limits. Membership, other grouped projections and ordered or
limited global counts use the general executor. `select_until` keeps materializing pairs so its callback can
cancel at any logical match. Disk-backed SELECT uses its own executor.

Each input, the frequency table and the result separately obey the row
and logical byte budgets. Each frequency entry costs eight bytes plus its
encoded key. The result requires one row and 32 bytes. Queries still
share one examined-row limit across sources. The limits exclude capacity,
allocator overhead and temporary values. A dense join can therefore fit
when its complete result relation would exceed the row budget. Its inputs
still have to fit. Use [spill](SPILL.md) for oversized inputs.

## Incremental counts

```blood
let watch = db.watch_count_join(stmt, budget)?
let initial = watch.count()
let from = watch.revision()
// After one or more commits, consume up to 16 complete revisions.
let current = db.poll_count_join(mut watch, 16)?
let through = watch.revision()
```

The native Blood watch accepts only the plain scalar count shape above.
For grouped totals by a parent field use [JoinWatch](JOIN_WATCH.md).
Seeding scans all vertices once. The count watch stores each qualifying
non-NULL source key by vertex ID and the two frequencies for every
distinct key, even if one side has no rows. It follows committed main.
A branch contributes on merge.

A poll charges every edit but projects the final version per changed ID
at the page boundary. For each affected key the old product is subtracted
before adding the new products. If both populations change from 1,000 to
999 while a new matching pair forms at another key, the count becomes
999 × 999 + 1 = 998,002. A poll returns the new absolute count even if
unchanged. Check `revision()` for progress. Intermediate transitions can
coalesce. Use the change feed if they matter.

### Watch limits and recovery

- `max_examined` covers all seed vertices, then every journal vertex write
  and deletion per poll, including overwritten and unrelated edits.
- `max_buffered_rows` bounds `retained_rows()` across **both** sources
  together. Size this separately from SELECT's per-input limit.
- `logical_bytes()` charges 16 bytes plus the encoded key per retained
  row, and another 16 bytes plus the encoded key per distinct bucket.
  `distinct_keys()` counts the union of keys on both sides.
  Allow additional space for the prepared statement, journal cache,
  allocator capacity, decoded revision and staging for changed IDs and keys.
- Publication follows validation of all counts and the final state budget.
  A failed page leaves both state and cursor unchanged. Retry a smaller
  page for work exhaustion or reseed at the head with larger limits.
  Zero commits is invalid. A foreign handle or expired history returns
  `Conflict`. Reseed after a reopen. No watch state is written to storage.

Regression tests cover [SQL execution](../graph/relational_count_tests.blood)
and [watch parity and recovery](../graph/count_join_tests.blood).
