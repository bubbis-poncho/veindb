# Preparing an embedded writer for repeated durable commits

Call `db.reserve_writes(bytes)?` on a writable database before a burst of writes or snapshot creation. The reservation belongs to the active write-ahead log. It accepts 1 through 8,388,608 bytes once per segment. Each store must have a single writable owner and an application-owned directory on a local filesystem. Do not modify its files from another process.

```blood
db.reserve_writes(2097152)?
db.commit(changes)?
db.name_snapshot("after_import")?
```

## What is paid up front

The call validates a singly linked regular file, opens without following a final symlink, checks its identity and appends zeros in chunks of at most 64 KiB. It synchronizes the file and length before enabling the write path. This operation consumes additional disk space and can fail, including for lack of space. After a storage error close the handle and reopen to reconcile before trying more writes.

The pinned KV writer maintains its logical append position independently of physical file length. Each commit still publishes the full record, indexes and journal changes together. The WAL overwrites the unused zero suffix. On Linux, KV's Ordered mode issues a synchronous fdatasync after each frame, retaining the data and metadata needed to read the update. File timestamps can lag. Other targets and handles without a reservation keep the normal Stable sync path. There is no timer, batching, background acknowledgement or shared sync between transactions. The reservation is a performance hint. Writes can extend beyond it. A call which triggers automatic rotation can still use fdatasync on its first new frame. Following calls return to the ordinary path until a new reservation.

## Repeated transaction updates

After a successful reservation, a transaction owner can retain one decoded schema with up to 16 KiB of serialized input. A commit reads the current catalog bytes and requires an exact match to reuse the decoded version. Larger catalogs take the ordinary decoding path. A read of an unnamed vertex can also save a second lookup when updating the name index. This hint records one ID and KV sequence. A committed change invalidates the hint. These two optimizations can survive log rotation and never change which synchronization operation is required.

## Deletes in a commit

```blood
db.commit_with(vein.Batch {
    vertices: [replacement], edges: [vein.Edge { src: 1, dst: 4, label: "Imports" }],
}, [2, 3], .Cascade)?
```

`commit_with` publishes one revision or nothing. A deleted vertex gives up its name and unique keys, so another row in the same call can take them. `.Cascade` removes the incident edges in both directions. `.Restrict` fails with HasEdges if an incident edge would remain. Edges listed in `unlinks` do not count, which differs from `revise_branch`, where restriction is checked before the other edits.

An unknown ID fails with MissingVertex, as does a new edge to a deleted ID. An ID that is listed twice, or both deleted and written, fails with InvalidRecord. With no IDs the call is an ordinary `commit`.

The call makes one pass over all forward edge keys, however many IDs it deletes. The journal entry lists the removed edges and has the form of a branch merge with deletions, so read IDs through `event.deleted_ids()`. Archives that contain it use the B04 and D04 layouts described in [branches](BRANCHES.md#publish-and-recover).

## Shutdown and recovery

Use a checked close. When closing a prepared handle with a nonempty memtable, V2 flushes to immutable storage and rotates the log to retire unused space. The cost belongs to shutdown. On abrupt termination, quiet error cleanup or an empty memtable the KV recovery scanner can see padding as a torn suffix, retain the suffix in a diagnostic file and truncate the original to the verified prefix. That may temporarily need additional disk space. Keep the diagnostic files for reconciliation. KV refuses interior gaps. Never treat a zero inside an otherwise populated log as permission to discard later writes.

## Verification

Run the focused tests with `blood --frozen test graph/log_reserve_tests.blood graph/salvage_tests.blood`. The fault simulator confirms errors on both reservation writes and on the sync. [Recovery receipts](SALVAGE.md) exclude padding and check the complete committed sequence. The process checks in `scripts/v2-trials ./vein-pilot --proof` trace complete writes and syncs before each acknowledgement and kill a disposable writer after its fiftieth acknowledged update. A separate 128-name trial alternates a committed change and a named snapshot and checks each stored value after reopening.

The durable pilot reserves 2 MiB once before starting its writer. Point trials reserve 64 KiB immediately before measuring the named snapshot. The 128-name test reserves 256 KiB once. All three expose reservation time separately. A measured snapshot latency covers the named operation on a prepared writer. Applications creating only one snapshot should also consider the setup time. These checks cover software behavior on the tested host and simulated schedules. A storage device that fails to honor sync needs separate testing.
