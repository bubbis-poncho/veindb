# Replayable storage failures

The tests use disposable virtual disks. No fault injection touches a user's graph or host filesystem. The recorded counts below come from the Blood 0.0.25 baseline and can change with the storage engine.

## Run

```sh
blood --frozen test graph/failure_disk_tests.blood graph/failure_tests.blood graph/failure_power_tests.blood graph/failure_corruption_tests.blood
```

## Error evidence

`failure_disk_tests.blood` supplies the simulated filesystem with a witness layer around the Blood simulated disk model. A schedule uses offsets relative to the operation under test. Blood's built-in write and read counters continue across fault-policy changes, so the witness adds the setup counters to each nonzero ordinal before arming. It counts EIO and ENOSPC plus failing write, read and sync calls underneath kv. A failed operation alone would not demonstrate that the intended fault fired.

Four focused cases force a write EIO, a file sync EIO that drops dirty data, ENOSPC and a short write followed by EIO. Each must fail to acknowledge, report the corresponding disk error and recover the original record and original revision with no partial second record.

`failure_tests.blood` covers commit, migration, compaction, restore and backup on separate disks. Each gets a one-byte storage cap, 16 ordinal schedules and one clean control. Read ordinals apply to backup after reopening without a warmed cache. Each operation class must encounter a witnessed EIO. Each mutating class must also encounter ENOSPC. Some ordinals can exceed an operation's length, so 90 runs do not mean 90 injected errors.

## Power loss

`failure_power_tests.blood` first counts the simulated mutating edges in a clean run of commit, migration, flush, compaction or restore. For each edge, every seed from 0 to 3 runs both an immediate cut before the edge and a cut just after it. The simulator must confirm every requested cut fired. Setup is repeated for each case. Compaction starts with an old and a replacement record in separate immutable tables. Acknowledged transactions must survive, while a transaction cut before acknowledgement can appear completely or remain absent. Checks include exact historical record values, current revision, journal length, logical integrity, catalog and lookup agreement, and fresh restore identity.

An interior zero hole followed by a persisted sector of an unacknowledged WAL append is outside the kv torn-tail recovery model. The test checks the unchanged 32-byte WAL header, zeros from offsets 32 through 511 and the marker at 512. The store must refuse to open as corrupt, retain the damaged WAL and allow a **separate restore** from the pre-operation logical image. This outcome requires a backup and does not demonstrate automatic recovery. The backup verifies the logical graph and catalog only. Keep the damaged original for investigation.

The local sweep observed 2 commit edges, 2 migration edges, 23 flush edges, 19 compaction edges and 32 restore edges. That produced 624 cut simulations plus five completed baselines. Four sector-gap schedules required the separate backup path. Both commit and migration hit this case for seed 1 after the first edge and before the second. Edge counts are measured dynamically and can change with the engine.

## Damaged media

`failure_corruption_tests.blood` records WAL boundaries after three separate acknowledged appends, removes the middle frame, swaps the last two frames and flips a byte inside a complete frame in separate trials. The open or integrity check must refuse each altered image and leave the affected file unchanged. A logical backup restores the original records separately. Another case deliberately alters an immutable table, then checks refusal and preservation of the damaged table.

## Scope

All tests use simulated disks with deterministic seeds and one owner. They cannot establish filesystem, controller, device, memory or real power-loss behavior. A storage system that forgets an entire acknowledged suffix including its metadata can expose an earlier internally consistent state. Detecting that needs an external record of acknowledged commits. Maintain independently stored backups and test restores.

## Bounded copy and real process termination

The separate [copy regressions](../graph/copy_tests.blood) exercise 24 simulations including a clean control. They check that the source remains valid and that an opened destination agrees with the pre-operation archive. A rejected copy that ran out of budget or reached corrupt data must have no published database identity.

The [durable update harness](../scripts/durable) runs additional Linux process tests, on fresh stores only. After each worker reports its fiftieth measured commit the parent sends SIGKILL to that child and reopens the store in a new process. It verifies every version, owner, slot and payload. The system page cache survives this test. Simulated disk interruption and syscall ordering cover different parts of the failure model.

The [paged-copy cut sweep](../evidence/copy-power.log) separately measured 87 mutating edges with a one-key page limit. Four seeds before and after each edge gave 696 interrupted copies. Six destinations opened and all six matched the original archive, including a pending branch. The other 690 were unavailable. The source matched its pre-cut backup throughout. None of the interrupted calls returned a successful acknowledgement. The clean control returned success and survived the subsequent simulated crash. Counts depend on the fixture and storage engine.

## Recovery from an independently recorded WAL boundary

The additional [salvage tests](../graph/salvage_tests.blood) exercise 64 commit and migration schedules, using two cut positions and seeds 0 through 15 for both operations. The [baseline notes](../evidence/README.md) record four cases with an interior gap in an unacknowledged append. Each recovered the recorded revision into a new sibling, compared its full backup with the original and checked that the damaged WAL bytes stayed unchanged. The other cases reopened normally and verified that acknowledged work survived.

Use [a WAL receipt](SALVAGE.md) only if it was captured before the fault and stored independently. The procedure deliberately excludes every byte after the receipt, so later acknowledged writes require other recovery evidence. Keep independent backups and preserve the original directory.
