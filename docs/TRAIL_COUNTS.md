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

When the only filters bind each endpoint ID to a nonnegative integer by
equality, `Database.pattern` and `Database.read` can use the primary plan.
[Counts with two bound endpoint IDs](PAIR.md) covers the intersection,
`Database.pattern_projected`, and the work and memory limits for those
queries. `Database.pattern_until` keeps the scan and its cancellation points.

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

The general watch retains link eligibility even if an endpoint fails a
vertex predicate. A leaf entering or leaving a filter visits its incident
links. A pure middle-vertex predicate change activates or deactivates an
entire subtotal. Each affected link contributes its old and final values once,
even if both endpoints and the link change. Deletion invalidates old incidence
across a delete and recreate cycle. Only the final version of each edited
item is projected. State and cursor publish together after all validation.

### Watching two known endpoints

A count watch with exactly two endpoint ID equalities uses the same primary
intersection. Each direction and label is independent. Bind parameters or
use integer literals. Any extra predicate selects the general watch.

```blood
let p = vein.Pattern.prepare("MATCH (a:RepoFile)<-[:Imports]-(h:RepoFile)-[:Imports]->(b:RepoFile) WHERE a.id = 1 AND b.id = 3 RETURN COUNT(*)")?
let w = db.watch_trails(p, vein.QueryBudget {})?
assert w.bound_pair()
let work = w.examined()
let rows = w.retained_rows()
let bytes = w.logical_bytes()
```

A middle vertex can supply at most one trail because each arm fixes a
source, label and destination. The watch retains the common IDs for which
the two stored links are distinct. It keeps a kind eligibility bit even
for a middle vertex of the wrong kind. Each endpoint has a separate bit
that can switch the entire count off or back on. On the pilot's 4,096-file
Imports topology, files 1 and 3 share just one importer, file 0. Seeding
this watch uses nine logical examinations and retains two rows (48 bytes).

Polling walks the delivered commits in order. An edge edit can touch either
or both arms. The watch coalesces the resulting hub IDs with edited or
deleted retained hubs, then checks each candidate at the delivered revision.
When more commits await delivery, historical point reads keep later changes
out of the result. Deleting a bound endpoint clears the old intersection.
Recreating the endpoint needs explicit links to restore any trail.

## Resource limits

`w.examined()` reports work charged to `max_examined` by the last successful
seed or poll. An empty poll reports zero. `w.retained_rows()` and
`w.logical_bytes()` report the current logical state. These measures apply
to both plans and stay unchanged after a failed poll.

For a **bound pair watch**, allow one row and 32 bytes for the endpoint
summary plus one row and 16 bytes per retained common ID. Seed work counts
each endpoint lookup, adjacency entry visited, opposite-arm probe and
common-hub kind lookup. Temporary adjacency pages start at up to 65 IDs per
arm and can grow to 256 IDs per arm, limited in total by `max_buffered_rows` and
`max_bytes / 8`. Polls charge every journal edit as below and each logical
edge or vertex lookup, including misses. A candidate needs at most two
edge lookups and one vertex lookup. A point lookup may read several
internal storage records. The watch never scans unrelated label ranges.

The **general count and watch** charge the following work and state.

- `max_examined` charges each scanned vertex and each link under the selected
  labels at seed or query time. Polls charge every journal vertex write,
  deletion, edge write and unlink, including unrelated changes. Revisiting
  a vertex's incident links charges each incidence examined. An edge can be
  charged twice if both endpoints change. The work allowance resets per poll.
- `max_buffered_rows` and `max_bytes` bound the retained logical state.
  Charge one row and 16 bytes for a vertex eligible in any role, one row and
  32 bytes per nonempty bucket, and for watches only one row and 96 bytes
  per link passing at least one arm's edge predicates, including its incidence
  keys. Allow at least one row and 32 bytes for the scalar result.
- `QueryStats` reports a scan. `matched` is the number of qualifying trails
  and `returned` is one. Cancellation runs during input scans and the
  per-hub reduction. The match counter advances by whole hub subtotals.

Both watch plans follow the same publication and failure rules.

- Logical charges exclude allocator overhead, the bound pattern, journal
  cache, one decoded event and temporary page maps. The maps scale with
  examined edits and affected incidence. Polls check the final retained
  state after all old charges are removed, so a same-size replacement fits.
- Work, state and unsigned count overflow return `TooLarge`. A failed poll
  leaves the previous count, revision and logical size unchanged. Retry a
  smaller page for excess work or reseed with more capacity.

The [enumeration comparisons](../graph/trail_count_tests.blood) exercise
all orientations and repeated labels. [Watch tests](../graph/trail_watch_tests.blood)
compare the journal view with fresh seeds and ordinary row queries.
[Bound pair tests](../graph/trail_pair_tests.blood) compare lagging pages
to ordinary rows captured at each revision, and exercise cascading deletes,
ID reuse, merging, exact resource limits and retry after read failures.
