# Incremental adjacency

Use `db.dynamic_project("Imports", .In)` to materialize compressed adjacency at the latest committed revision. The projection is local to this open database instance. Reading it with `p.walk(mut scratch, roots, depth, limit)` uses its recorded revision even as new commits arrive. Read that revision with `p.revision()`.

Call `db.refresh_projection(mut p)` to advance to the latest revision. This consumes the committed journal one event at a time. For each distinct source touched by link edits for this direction and label, it reads that row once from the live ordered index. The latest sorted list replaces previous edits to the same row. After all input reads succeed, refresh discards a replacement if the effective baseline row already yields exactly those targets. Deletion markers participate in this comparison. The projection then publishes the new revision. A journal gap fails and preserves the old projection. Deletion tombstones suppress edges from older versions even when an ID is reused. Property-only changes require no adjacency reads.

For a current read with a replay budget, call `db.auto_walk(mut p, mut scratch, roots, depth, limit, max_replay)`. The return value includes `revision`, `result`, and `path`.

| Path | Condition |
|---|---|
| Projected | Projection is current |
| Refreshed | Outstanding commits fit the replay budget |
| Direct | The pending commits exceed the replay budget or the log expired. Walk the live disk-backed index and leave the projection untouched. |

Use `db.walk_at(pin, roots, label, direction, depth, limit)` for a historical traversal by process-local MVCC snapshot. This does not require the in-memory projection. The underlying snapshot scan materializes the matching edges from one source at a time. Live direct walks can stop partway through a source.

The replay budget limits journal revisions. A single transaction may affect many rows. `p.changed_rows()` counts replacement rows. Replacement targets are sorted 64-bit IDs stored as unsigned base-128 gaps, starting at zero. Walks decode them on demand. The baseline uses dense 32-bit ordinals. A query after topology edits uses a visited set. The overlay_bytes method counts only the encoded target bytes, excluding keys, row metadata and allocator slack. Overlays and deletion timestamps grow with distinct sources and IDs touched. Use walk_bounded to allow a budgeted rebuild after broad churn. This implementation keeps the immutable baseline and changed rows in memory. The disk-backed paths read the persistent ordered edge indexes.

## Bounding churn

`db.walk_bounded(mut p, mut scratch, roots, depth, limit, budget)` accepts a ProjectionBudget. Set max_replay for outstanding revisions, max_edits for changed records and max_overlay_bytes for logical resident and staged changes. The cost includes gap bytes and fixed charges for replacement rows, membership entries and tombstones. An individual decoded event, baseline CSR, traversal scratch, allocation slack and map overhead are separate. The default limits are unlimited and rebuilding is disabled.

A failed budget check preserves the old generation. With max_rebase_bytes set, the planner can construct a fresh CSR within that separate payload allowance and report Rebased. Otherwise it walks live keys and reports Direct. During consolidation both generations coexist. The [churn test](../graph/dynamic_tests.blood) exercises exact budget boundaries and 32 deletion and reuse cycles.
