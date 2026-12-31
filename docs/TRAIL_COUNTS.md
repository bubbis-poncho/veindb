# Exact two-hop trail counts

Use `RETURN COUNT(*)` to count ordered trails through a middle vertex. For
example, find the number of ordered colleague pairs at qualifying workplaces.

```cypher
MATCH (a:Person)-[x:Works]->(o:Org)<-[y:Works]-(b:Person)
WHERE a.age >= 21 AND o.open = true AND y.since <= 2025
RETURN COUNT(*) AS colleagues
```

[Pattern](pattern.md) supports this scalar projection through
`Database.read`, `Database.pattern` and `Database.pattern_until`. Use exactly
two directed segments, each with a minimum and maximum of one hop. Either
direction and either label may be used on each segment. Other projections,
`ORDER BY` and `LIMIT` are excluded from a count statement. The result
contains one unsigned integer, zero when there are no matches. A typed
`Pattern` can set `fields: ["COUNT(*)"], columns: ["n"]`.

## What is counted

Every directed relationship has one identity, its stored source, label and
destination. For each middle vertex, let L and R be the sets of relationships
that qualify on each arm. The count for that vertex is

```text
|L| × |R| − |L ∩ R|
```

Every ordered choice picks one edge from each set. Exactly the choices on the
diagonal reuse a relationship, which the ordinary trail matcher forbids.
Labels distinguish parallel edges. A self-loop eligible on both arms contributes
one forbidden choice, even when both traversals point forward. Vertices can
repeat. Two people connected through two employers contribute at both.

When all 1,000 people work for one organization and pass both filters, the
result is 999,000. The executor reads the vertices and forward keys for each
distinct label once and aggregates arm counts per middle vertex. It never
builds the 999,000 rows. The usual row projection remains available for
applications that need to see the individual pairs.

Each arm's scalar predicates are evaluated independently on its source data.
As a result a nonscalar property on a candidate vertex or edge can fail the
count even when an expanding row query would never reach that record.
`length(path)` is always two.

## Following commits

```blood
let p = vein.Pattern.prepare("MATCH (a:Person)-[:Works]->(o:Org)<-[:Works]-(b:Person) RETURN COUNT(*)")?
let w = db.watch_trails(p, vein.QueryBudget {})?
let first = w.count()
let from = w.revision()
// After more commits, advance through at most 16 complete revisions.
let current = db.poll_trails(mut w, 16)?
let through = w.revision()
```

A `TrailWatch` is an in-memory view on one open owner. Polling returns the
current total at the delivered revision, including when the page is empty.
Intermediate changes in the page can cancel. Read `db.changes` if every
transition matters. Branch edits enter this view on merge. Reseed after
reopen or a retention gap. A foreign owner or expired revision returns
`Conflict`. A zero poll size returns `InvalidLimit`.

The watch retains link eligibility even if an endpoint currently fails a
vertex predicate. A leaf entering or leaving a filter visits its incident
links. A pure middle-vertex predicate change activates or deactivates an
entire subtotal. Each affected link contributes its old and final values once,
even if both endpoints and the link change. Deletion invalidates old incidence
across a delete and recreate cycle. Only the final version of each edited
item is projected. State and cursor publish together after all validation.

## Resource limits

- `max_examined` charges each scanned vertex and each link under the selected
  labels at seed or query time. Polls charge every journal vertex write,
  deletion, edge write and unlink, including unrelated changes. Revisiting
  a vertex's incident links charges each incidence examined. An edge can be
  charged twice if both endpoints change. The work allowance resets per poll.
- `max_buffered_rows` and `max_bytes` bound the retained logical state.
  Charge one row and 16 bytes for a vertex eligible in any role, one row and
  32 bytes per nonempty bucket, and for watches only one row and 96 bytes
  per link passing at least one arm's edge predicates, including its incidence
  keys. Allow at least one row and 32 bytes for the scalar result. Use
  `w.logical_bytes()` for the state charge.
- Logical charges exclude allocator overhead, the bound pattern, journal
  cache, one decoded event and temporary page maps. The maps scale with
  examined edits and affected incidence. Polls check the final retained
  state after all old charges are removed, so a same-size replacement fits.
- Work, state and unsigned count overflow return `TooLarge`. A failed poll
  leaves the previous count, revision and logical size unchanged. Retry a
  smaller page for excess work or reseed with more capacity.
- `QueryStats` reports a scan. `matched` is the number of qualifying trails
  and `returned` is one. Cancellation runs during input scans and the
  per-hub reduction. The match counter advances by whole hub subtotals.

The [enumeration comparisons](../graph/trail_count_tests.blood) exercise
all orientations and repeated labels. [Watch tests](../graph/trail_watch_tests.blood)
compare the journal view with fresh seeds and ordinary row queries.
