# Storage budgets

`Database.create`, `Database.open` and `Database.open_mapped` use a
32-descriptor budget per owner. The options on a handle apply until close.
Reapply any nondefault settings on reopen. A fresh directory can be created
with a lower budget.

```blood
let options = vein.DatabaseOptions { descriptor_budget: 16 }
let db = vein.Database.create_with(path, options)?
{
    errdefer db.close_quiet()
    db.commit(batch)?
    db.maintain()?
    let stats = db.storage_stats()
    assert stats.peak_descriptors <= options.descriptor_budget
}
db.close()?
let reader = vein.Database.open_with(path, options)?
defer reader.close_quiet()
```

The minimum budget is eight. Allow room in the process for application
files, libraries, other databases and any auxiliary owners. Copy targets,
spill stores and disk projection builders each have their own budget of
12. An independently opened disk projection uses 32. VeinDB leaves the
process file limit unchanged.

## File lifetimes

The KV owner uses a filesystem layer to hold the lock and active WAL
open, reserve two slots for transient operations, and lend the remaining
slots to immutable tables and blob files. A read borrows a descriptor for
the duration of its I/O. Under pressure the layer closes the least recently
used eligible descriptor. The next read opens the same path without
following a final symlink and checks the file type, stable identity, size
and modification time before returning data. Reopen errors propagate to
KV. Keep the directory under exclusive control and do not replace files
while the database is open.

With `mapped: true`, immutable files can release their descriptors after
mapping. This mode requires virtual address space for the mappings.
New files that the KV engine falls back to reading through descriptors
remain subject to the budget. The default uses ordinary reads.

## Measurement and maintenance

`db.storage_stats()` reports open and peak managed descriptors, evictions,
reopens and refused opens due to the configured budget. These counters
cover the owner's filesystem layer. They exclude unrelated application
descriptors and short-lived descriptors internal to system calls.
Write counters sum successful writes by file type, including staging
files. Measure kernel write accounting separately. File counts, bytes
per level, blob bytes, active snapshots and memtable size describe current
KV state. Counters reset on reopening.

`DatabaseOptions` also exposes `memtable_bytes`, `l0_trigger`,
`l1_max_bytes`, `level_ratio`, `target_file_bytes`, `blob_threshold` and
`blob_file_max_bytes`. These settings affect memory and compaction behavior.
Use the paired workload before changing defaults. `db.maintain()` flushes,
drains compaction work selected by the KV level thresholds, then collects
eligible blob segments with at least one percent dead space. It runs
synchronously and may be expensive. Partial tables below their level
threshold and snapshot-pinned versions may remain.

## Regression check

After `scripts/check`, run `scripts/descriptor-check` on Linux with
`/proc` mounted and an inherited soft descriptor limit of at least 1,024.
The check runs one release pilot per limit (64, 128, 256, 1,024) with
16 inherited application descriptors. Each pilot creates a fresh store,
flushes over 64 immutable blob files, runs maintenance and alternates
ordinary and mapped owners for 1,000 reopen cycles. Every cycle verifies
data and compares the live descriptor count to `/proc/self/fd` before
and after closing the database.

The default memtable is 8 MiB. The level-zero trigger is 32 files, the
level-one budget is 8 MiB, the ratio is 256 and the table target is 4 MiB.
An explicit flush consolidates the initial run into level two when at
least two tables reach the configured target size in aggregate or when
eight tables accumulate. It skips consolidation if there are deeper
tables, active snapshots or more than 256 MiB of tables and blobs.
Consolidation also checks for dead blobs. This one-time rewrite separates
overlapping key ranges for point reads and isolates early hot updates. Later flushes follow KV policy.
Point reads retain a single decoded vertex of up to 4 KiB per owner.
Every publication attempt invalidates that entry before the WAL write.

For successful operations on the pinned KV format, `flush_table_bytes`
attributes the SST installed just before each WAL rollover to the flush.
`rewritten_table_bytes` covers the remaining SST writes, including compaction
and blob collection. Failed attempts can leave incomplete attribution.
Use `db.storage_inventory()` for an explicit full scan of logical key and
value sizes by current, journal, historical, index and other records.
This scan excludes file framing and stale data hidden by KV.
