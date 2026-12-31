# Durable row watches

Use a native [row watch](WATCH.md#unordered-rows) for a single-kind, unordered query without a limit. A checkpoint saves its materialized rows and delivered revision together. Writes to the source database incur no checkpoint work. The separate file leaves the `vein/4` format unchanged.

## Delivery and restart

Prepare and bind the same query on every startup. Give each view a dedicated path in an existing private directory outside the database. Supply a durable, unique store incarnation from application metadata and a stable view name.

```blood
let cp = vein.RowCheckpoint {
    path: checkpoint_path, incarnation: store_incarnation, view: "expensive-products",
    max_bytes: 8388608,
}
let q = vein.Query.prepare("SELECT sku, price FROM Product WHERE price >= ?")?.bind([.UInt(100)])?
let budget = vein.QueryBudget { max_buffered_rows: 5000, max_bytes: 1048576, max_examined: 100000 }
```

On first initialization, seed the result and deliver its rows to the application. Acknowledge only after the application has durably handled the result.

```blood
let initial = db.watch(q, budget)?
let revision = initial.revision()
// Consume initial.ids() and initial.row(id) at this revision.
db.ack_rows(initial, cp, revision)?
```

After reopening the same database, load the acknowledged state. Call the ordinary poll API for each bounded page.

```blood
let watch = db.resume_rows(cp, q, budget)?
let changes = db.poll_rows(mut watch, 16)?
let delivered = watch.revision()
// Durably apply changes before acknowledging delivered.
db.ack_rows(watch, cp, delivered)?
```

A poll coalesces changes by source ID and advances through at most 16 complete commits in this example. Even an empty page can advance the revision. A failed poll leaves the watch unchanged. A failure after polling and before acknowledgment can cause redelivery. Make downstream updates idempotent and track the delivered revision. The checkpoint and external side effects have separate commit boundaries. A retry may coalesce a different set of revisions if more commits have arrived.

## Identity and recovery

- Generate a new incarnation for each store creation, fork, restore, rollback or replacement. Never derive it solely from a path or revision. The source format lacks a persistent store UUID. A checksum of the journal record at the saved revision adds a consistency check. Distinct histories can have an identical record there, so the caller must supply the correct incarnation.
- Incarnation and view must be nonempty. The saved binding includes the kind, projected columns in order, and predicates in order with their exact operators and typed values. Rebinding a parameter to a different value or signedness requires a fresh view.
- Acknowledgment checks the open handle, the exact revision supplied, and any prior checkpoint before writing. Retrying the same revision is allowed. Regressing the cursor is refused.
- Resume requires a positive revision at or below the current head and within retained history. Retention can rewrite the journal record at the floor and invalidate a checkpoint even at that revision. Keep history through the oldest required acknowledgment and coordinate retention with consumers.
- Missing files, invalid records, unsupported versions, mismatched identities, expired history and budget errors propagate to the caller. There is no automatic reseed. If recovery is impossible, reconcile downstream state, seed from the current database, and use a fresh checkpoint path. Preserve the old file for diagnosis.

## Storage and bounds

Use one writer per path and protect the parent directory from concurrent replacement or symlink changes. The file contains cleartext query values and projected data. Blood creates a sibling temporary file with POSIX mode `0644` subject to umask. Use a private directory such as mode `0700`. Reads reject final symlinks and non-regular files. Existing unrelated or damaged files fail validation before replacement. The versioned `VRW00001` file uses an XXH64 checksum for accidental damage. It offers no authentication or protection against deliberate edits or rollback.

`Fs.write_durable` with `.Stable` syncs and closes the temporary file, renames it over the prior checkpoint, and syncs the directory. Failures before rename leave the prior checkpoint intact. A directory sync failure can leave the new file visible with uncertain durability. Reopen and inspect the saved revision before deciding whether to replay.

- `RowCheckpoint.max_bytes` bounds one complete encoded file including the binding, framing and checksum. The default is 64 MiB. Oversized files can return a filesystem error during the bounded read. No file count or frame length is used to preallocate a collection.
- `QueryBudget.max_buffered_rows` and `max_bytes` bound each materialized state using [row accounting](WATCH.md#bounds-and-recovery). `max_examined` limits each checkpoint row pass independently, including prior validation, current encoding and restore. Size it for the largest saved result even when poll pages usually touch few rows. A new budget may be supplied on resume.
- Checkpointing sorts all source IDs and rewrites the complete view. Validation of the previous file decodes one row at a time. Restore reads the complete file and reconstructs the row map without scanning source vertices. Allow additional memory for file buffers, the query, sorted IDs, transient frames, containers, and one journal record. These limits are logical bounds. Large individual journal records and allocator overhead can increase peak memory.
