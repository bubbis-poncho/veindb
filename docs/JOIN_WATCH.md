# Incremental grouped joins

Use a `JoinWatch` when you repeatedly need a count or signed total grouped
by a field on the referenced vertex. For example, an author can move to a
different team while the notes continue to reference the same author ID.

```blood
let stmt = vein.Select.prepare(
    "SELECT Author.team, COUNT(*) AS n, SUM(Note.amount) AS total FROM Note JOIN Author ON Note.author = Author.id WHERE Note.active = ? AND Author.enabled = ? GROUP BY Author.team"
)?.bind([.Bool(true), .Bool(true)])?
let watch = db.watch_join(stmt, vein.QueryBudget {})?
let initial = watch.groups()
let initial_revision = watch.revision()
// After one or more commits, consume up to 16 complete revisions.
let changes = db.poll_join(mut watch, 16)?
let delivered = watch.revision()
```

Pass a bound [relational SELECT](relational.md) directly. The first source
supplies a foreign key and the second source supplies the vertex ID.
The equality may be written in either order. The projection must contain the
right-side group key, `COUNT(*)`, and optionally `SUM` of one left-side
field, in that order. Both sources accept fixed scalar predicates. The
watch rejects other shapes, including unbound parameters, additional
aggregates, membership subqueries, ordering and finite limits.

Each qualifying left vertex contributes once if its reference matches a
qualifying right vertex. Multiple left IDs with identical values count
separately. Missing, NULL, negative or nonnumeric references cannot match a
vertex ID. A missing parent can enter the join later. NULL group keys form
one group, and a text key such as `"3"` remains distinct from the number 3.

`groups()` returns the current `JoinGroup` values in ascending SQL key
order. `count` includes rows with NULL amounts. `sum` is absent when the
query omits SUM or every joined amount in the group is NULL. Non-NULL
joined amounts must fit a signed 64-bit integer. Subtotals use wider
arithmetic and only the final group sum must fit in signed 64 bits.
A group disappears when its last joined vertex leaves.

## Polling and recovery

A poll coalesces the specified page and returns one `JoinDifference` per
changed key, sorted by key. Each difference includes the prior and final
group. Absence on either side signals creation or removal. Only the last
version of an edited ID in the page is projected. Moving a reference and
changing its parent in one commit contributes the final pair exactly once.
A successful poll advances through the delivered revisions even when no
groups change. Use `db.changes` for the individual committed events.

The watch follows committed main. Branch edits become visible on merge.
A zero page count is invalid. Budget, decoding, type or arithmetic failures
leave the revision, rows and groups unchanged. A poll on another database
handle or after a retention gap returns `Conflict`. Reseed after a reopen
or an expired cursor. The watch lives in memory and adds no writes to the
database.

## Cost and budgets

Seeding scans the vertices once. The watch retains the qualifying rows
and keeps a count and subtotal per foreign key, including references to
missing parents. Polling updates only the touched keys and groups. Changing
one parent can transfer the contributions of many children without
iterating those children. Sorting the differences depends on the number of
changed groups. Calling `groups()` copies and sorts every group.

- `max_examined` counts all scanned vertices at seed time and all journal
  vertex edits and deletions per poll, including repeated and unrelated
  edits. The maximum number of complete revisions comes from the poll call.
- `max_buffered_rows` bounds the combined retained source rows. These
  include filtered-in parents without children and qualifying children
  that carry a possible ID but have no matching parent.
- `max_bytes` bounds the logical state reported by `logical_bytes()`.
  Each child costs 32 bytes, each parent 40 plus group text bytes, each
  distinct foreign key 56, and each group 64 plus the encoded lookup key
  and the original text payload. Updates check the final live size, so a
  same-size replacement fits a full watch.

These limits exclude the bound plan, allocator and container overhead,
journal decoding, temporary staged changes and returned data. The reader
needs room to decode a complete revision. A single large commit can exceed
the work budget even with a page count of one.

The [join watch tests](../graph/join_watch_tests.blood) compare groups and
replayed differences against a fresh SQL query at the delivered revision.
