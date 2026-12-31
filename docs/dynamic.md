# Incremental adjacency

Use `db.dynamic_project("Imports", .In)` to materialize the latest committed
revision for one label and direction. The projection belongs to the open
database instance. `p.walk(mut scratch, roots, depth, limit)` reads
`p.revision()` even as new commits arrive. It does no database I/O.

Use `db.refresh_projection(mut p)` to advance to the latest revision. For
example, a service expecting eight walks between updates can set a replay
limit and a logical memory limit alongside its read hint.

```blood
let p = db.dynamic_project("Imports", .Out)?
let scratch = Scratch.new()
let budget = ProjectionBudget {
    max_replay: 32, max_edits: 4096,
    max_overlay_bytes: 65536, expected_walks: 8,
}
let walk = db.walk_bounded(mut p, mut scratch, [1], 3, 100, budget)?
```

The returned `PlannedWalk` includes `revision`, `result`, and `path`.
`db.auto_walk(mut p, mut scratch, roots, depth, limit, max_replay)` is
the convenience form with a replay limit alone.

| Path | When used |
|---|---|
| Projected | The existing projection is current and fits the budget. |
| Refreshed | The retained journal advances the projection within budget. |
| Rebased | Replay is unavailable or over budget, and a fresh CSR fits a separate positive `max_rebase_bytes` allowance. |
| Direct | Replay is unavailable or over budget and no rebuild fits or was requested. Walk live keys and leave the projection unchanged. |

`db.refresh_bounded(mut p, budget)` applies the same replay and overlay
limits without choosing a fallback. It returns `Error.TooLarge` for budget
exhaustion. A journal gap fails the refresh. Errors preserve the previous
projection, cursor and last successful refresh report. For historical
traversal by process-local MVCC snapshot use
`db.walk_at(pin, roots, label, direction, depth, limit)`. This separate
path materializes one source at a time. Live direct walks can stop partway
through a row.

## Updating and reading rows

Refresh reads contiguous journal events in revision order and groups edge
edits by source in the projected direction. For `.In` the source of a row
is the stored destination. Each source uses one of two representations.

* A sparse change to a hub keeps sorted entries containing the target ID,
  the last edit revision and its presence flag. Repeated edits to a target
  replace one entry. A change back to the effective compressed sparse row
  (CSR) baseline removes that entry. A single unlink on a clean hub needs
  no adjacency index reread.
* A row selected for packing uses one ordered index prefix scan after
  journal replay. The targets are stored as unsigned base-128 gaps between
  sorted 64-bit IDs, starting at zero. Subsequent sparse changes can reuse
  this packed row and stage only its edits. A differing target lets refresh
  skip a full comparison while that difference still holds. When the
  difference can disappear, refresh checks the merged sequence exactly
  and discards a replacement that matches the effective CSR row.

A single edited source with a CSR degree of 2 through 31 can keep up to
eight edits. This trades up to 192 logical payload bytes for avoiding an
index scan on a short row. If a second source changes, or the staging
budget cannot fit the edits, refresh releases the temporary list and
packs the row. Degrees zero and one and previously packed short rows
always use a prefix scan.

For a CSR or packed row of degree 32 or higher, the edit limit is the degree divided by
`24 * weight`, rounded down and clamped to 1 through 64. The weight is
`1 + min(7, expected_walks / 8)` using integer division. This bounds the
cost of sorted insertion and favors shorter edit lists for read-heavy
workloads. `expected_walks` is a caller estimate, defaulting to one.
Crossing the limit switches the source to a single prefix scan for that
refresh. A deleted source cannot reuse its former row.

A cascade can delete edges without listing individual unlinks in the
journal. Tombstones suppress the prior CSR row of a deleted source and
targets from earlier versions. Recreating the ID restores its membership.
Only links written after the deletion are visible. All fallible journal
reads, budget checks and prefix scans finish before publication.

Walks merge targets and edits in ascending ID order, preserving breadth-first
depths, root order and truncation. Existing IDs use generation-stamped
marks and 32-bit queue ordinals in `Scratch`. Only IDs outside the baseline
need a per-walk visited set. Reuse scratch across walks and projections.
A clean projection delegates to its original CSR walker.

## Accounting and cancellation

`max_replay` limits the number of journal revisions. `max_edits` counts all
decoded vertex writes, links, unlinks and deletions, including changes to
other labels. `max_overlay_bytes` limits logical peak staging and resident
cost together. These three limits default to unlimited. A rebuild is disabled
by default. During a rebuild both generations coexist.

| Method | Logical units |
|---|---|
| `p.changed_rows()` | Rows with retained edits or packed replacements |
| `p.overlay_bytes()` | Gap bytes plus 24 bytes per retained edit |
| `p.overlay_cost()` | Payload plus 40 bytes per changed row and 16 bytes per membership entry or tombstone |
| `p.last_refresh().peak_overlay_bytes` | Previous cost plus peak staged payload, 48 bytes per staged source and 32 bytes per staged membership entry or tombstone |

For example, the first unlink on a clean 128-target hub stages 72 logical
bytes and retains 64. A later update charges the previous generation and
the copied edit list while staging. These are logical charges. They exclude
the CSR, one decoded event, scratch, allocation slack and map overhead.
Membership and deletion timestamps grow with distinct IDs touched.

`p.last_refresh()` reports work for the last successful refresh. Each
`dirty_rows` source contributes to either `delta_rows` or `reread_rows`.
`compacted_rows` counts sources switched from sparse to packed processing.
`reread_edges` counts targets scanned in the adjacency index. A successful
no-op refresh reports zero work and the existing overlay cost as its peak.
A rebase clears the report.

For cooperative cancellation use
`db.refresh_until(mut p, budget, { stats => stats.examined >= 10000 })`.
The callback is polled before staging, on each decoded event, on each
changed record, during prefix scans and after each prepared source. It
receives `QueryStats` with the scan plan. `examined` counts events, changed
records and reread targets. `matched` counts prepared sources. Returning
true raises `QueryCancelled` with progress and preserves the previous
generation. The final in-memory publication runs without callbacks.

The [original churn tests](../graph/dynamic_tests.blood) cover exact
budget boundaries and 32 delete/reuse cycles. The
[delta tests](../graph/dynamic_delta_tests.blood) compare both directions
with live and rebuilt walks across limits, sparse and packed changes,
merges, cancellation and repeated 24-revision edit sequences. The
[broad churn tests](../graph/dynamic_churn_tests.blood) exercise cold and
warm walks, untouched roots, peak staging and the short-row fallback.
