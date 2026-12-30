# Revisions, experiments and recovery

A new database starts at revision 1. Each published data batch, removal or migration increments the revision in the same stable write as its records and indexes. An empty batch leaves it unchanged. Metadata such as a named reference can change without advancing the data revision. Use the same handle for a sequence of operations.

## Experiments

```blood
let _ = db.control("CREATE SNAPSHOT before_import")?
let _ = db.control("CREATE BRANCH experiment FROM before_import")?
db.edit_branch("experiment", vein.Batch {
    vertices: [vein.Vertex { id: 8, kind: "products", props: r#"{"price":20}"# }],
})?
let before = db.read("SELECT * FROM products AS OF before_import", [], vein.QueryBudget {})?
let proposed = db.view("experiment")?
let differences = db.compare_main("experiment")?
if differences.conflicts.is_empty() {
    let _ = db.control("MERGE experiment INTO main")?
}
```

Creating a named snapshot stores a reference to a journal revision. The branch stores the shared base and its own net vertex upserts, edge upserts and unlinks. It supports repeating an experiment without touching main. A [branch delta](BRANCHES.md) can also delete vertices and propose a new catalog. To discard an unmerged import, call `db.drop_reference("experiment")`. Merging consumes the branch in the same publication as its data.

`db.diff("experiment")` shows the staged batch against the base. Use `db.branch_delta("experiment")` for deletions and proposed catalog changes. `DIFF experiment AGAINST main` via `db.control` and `db.compare_main` compare the [changed identities](BRANCHES.md) and expose conflicts. A merge checks concurrent changes to the same identities, endpoints, unique keys, names and catalog. Identical concurrent edits converge. An unresolved conflict leaves both sides untouched. Use `proposed.preview(next_catalog)` to check constraints against an experiment before migrating main.

`db.as_of(revision)` returns detached historical rows and edges. For application time, `db.as_of(revision)?.valid_at("Rate", "begin", "end", instant)?` selects signed integer half-open intervals at that transaction revision. These fields are supplied by the application. Changes to past validity intervals become visible only from the revision that recorded the correction.

## Point reads at retained revisions

```blood
let old = db.vertex_as_of(42, revision)?
let link = db.edge_as_of(42, "Imports", 51, revision)?
let schema = db.catalog_as_of(revision)?
let result = db.read("SELECT price FROM Product WHERE id=? AS OF REVISION ?",
    [.UInt(42), .UInt(revision)], vein.QueryBudget { max_examined: 1 })?
```

These lookups work after reopen without rebuilding a detached graph.
Missing vertices and edges return `.None`. A revision outside the retained
interval fails with `InvalidRecord`. A scalar SQL ID equality uses a primary
lookup for plain `AS OF`, including named snapshots and branches. The query
still evaluates the remaining predicates and charges the normal row budget.
[Valid-time queries](BITEMPORAL.md) check every interval of the selected kind.

## Storage and upgrade

New stores carry the `vein/4` marker. Rebuild `vein/2` and `vein/3` stores in
a fresh directory. Keep the original data and its matching binary until
verification and application checks succeed.

The journal remains an ordered record of committed changes. Within the
same atomic publication, a vertex stores its originating revision in an
[EV04 header](CODEC.md). A forward edge stores a zero byte, an eight-byte
big-endian revision and its JSON properties. Current records serve as
their own historical witnesses. Only displacement by an edit, unlink or
deletion moves the prior value into the `R` index. Catalog versions,
tombstones and endpoint deletion boundaries always use `R`.

A point read checks the current record first. For an older or missing row,
one bounded forward seek under its identity finds the latest retained
value at or before the requested revision. Keys sort by the big-endian
complement of their revision. A historical edge additionally checks both
endpoint deletion boundaries so reusing an ID cannot resurrect a link.

Retention folds the prefix into a checkpoint. Surviving primary records
keep their original bytes. Their effective start is the later of their
stored revision and the history floor. Values displaced after that floor
get a checkpoint entry in the history index. The checkpoint and deletes
must fit in one write batch. Full and differential restores rebuild primary
and displaced versions from the journal. Both `verify()` and [scrub](SCRUB.md)
check the witnesses and reject missing, substituted or redundant versions.

### Memory during retention

At the current head, retention reads one journal event at a time. It checks
each vertex against its stored version and stamp. Only displaced vertices
remain in the replay map until an edit or deletion resolves them. Edges
remain available to replay cascades. Ordered primary scans emit the final
rows directly into the canonical checkpoint and check the counts. A
missing or conflicting witness aborts before publication. A request for an
older revision still requires reconstruction of that historical image.

This reduces transient vertex copies. Memory still depends on the largest
input event (which can itself be a checkpoint), displaced rows, edges,
deletions, the encoded checkpoint and KV write buffers. The floor, version
pruning and replacement journal event share one atomic write. The
`vein/4` layout and archive formats are unchanged.

To compare two 10M indexed preflights from the same compiler, KV lock and
host configuration, run `scripts/checkpoint-report BASE.jsonl NEW.jsonl --gate`.
It replays the workload and scrubbed copy, then requires at least a 25%
reduction in worker high water through the successful checkpoint. The
separate seed and copy processes are excluded. Compare checkpoint time
separately. Use the runner checksums to authenticate the input files.

## Incremental groups

```blood
let groups = db.subscribe("SUBSCRIBE SELECT category, SUM(amount) FROM transactions GROUP BY category")?
let changes = db.poll(mut groups, 8)?
let total = groups.total("travel")
```

The initial materialization reads the selected kind. Group keys must be strings and amounts must fit signed 64-bit arithmetic. Updates maintain sum and count for changed keys, coalescing complete committed revisions. Overflow or invalid input leaves the subscription at its earlier revision. A grouped view holds one contribution per participating ID and one total per group. It lives in the application, as do [incremental row watches](WATCH.md). Poll frequently and keep commits bounded.

## Retention and logical backups

- `db.history_start()` gives the earliest available revision. `db.retain_from(revision)` replaces the prefix with one canonical checkpoint. Drop or merge older pinned references first. A lagging subscription fails with Conflict and must be reseeded. A dynamic graph can fall back to direct traversal.
- `db.backup()` validates the store, replays its retained history and compares the resulting image to live rows, edges and catalog. VEINDB03 and the [extended VEINDB04](BRANCHES.md) store retained changes, named snapshots and outstanding branch edits with a checksum. The checksum detects accidental damage. Use trusted archives only.
- Save the full backup and its revision together. Later, `db.differential(base_revision)` creates VEINDD03 or VEINDD04 with subsequent events, the current retention boundary and named heads. The base revision must still be retained. The differential verifies the base revision and logical image, reconstructs the target checkpoint if retention advanced and checks the resulting full archive.
- Restore into a fresh path via `Database.restore(path, full)` or `Database.restore_differential(path, full, delta)`. Run `verify()`, compare expected counts and important records, close and reopen before adoption. Keep the original and independent backups until the restored store has passed these checks.
- VEINDB01 and VEINDB02 restore into the current format. Opening a vein/1 store preserves its starting state as a journal checkpoint at its first successful publication. No Rust store is compatible.
- Large journal events from 4 KiB through 16 MiB use EJZ1 Zstandard frames when compression reduces the value. Decompression verifies a bounded size and checksum. Other events remain plain JSON. The kv layer places large values in separate blob files on flush. A large value still needs to fit the application's record and decoding budgets.

Use [historical spill](HISTORY_SPILL.md) for disk-backed relational replay. Full verification, migration, detached history reconstruction, complex branch changes and archives materialize data in memory. Individual full or differential restore operations need room for a publication batch. For a bounded, same-format database copy use [copy_to](copy.md). The [capacity test](../evidence/README.md) exercises checked pages, streaming reads, independent copies and bounded writes. See [the fault model](FAULTS.md) for what happens when the log itself cannot be read.
