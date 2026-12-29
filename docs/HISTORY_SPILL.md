# Disk-backed historical SELECT

Pass a retained main revision and a fresh scratch path to `Database.spill_history_each`. The revision is a separate argument. The SQL and parameters follow `spill_each`, including ordering, joins and grouped aggregates. To query a named snapshot, pass its retained revision. Unmerged branch work stays private.

```blood
let report = db.spill_history_each(
    scratch, revision,
    "SELECT id, name FROM File WHERE name=? ORDER BY id",
    [.Text("notes")],
    vein.SpillBudget { max_page_rows: 32, max_page_bytes: 65536 },
    { stats => stats.examined >= 100000 },
    { row => consume(row) },
)?
```

The consumer returns true to continue or false to stop after the delivered row. A true cancellation callback interrupts replay or SQL with `QueryCancelled`. The cancellation callback sees the cumulative rows examined. The report separates `events`, `replay_rows` and `replay_bytes` from the SQL-only `result`, which includes columns, query stats and spill writes.

Replay starts with the retained checkpoint and reads one journal event at a time through the requested revision. It stages vertex and name keys in a disposable disk store. Deletes and all replaced names are released before new owners are written, including swaps and mixed branch merges. Edge and schema events advance the revision without copying graph indexes or applying current schema to old rows. The live store remains unchanged.

Use an absent path inside a private directory. The operation refuses existing paths and creates separate replay and SQL subdirectories. Successful completion removes both. Failure attempts cleanup of owned scratch only. A process crash or I/O error may leave sensitive scratch files behind.

`max_examined` covers replayed vertex upserts and deletes plus SQL input rows. `max_spill_bytes` covers logical row and name writes, tombstone keys and SQL spill writes. `max_page_bytes` also limits each encoded historical vertex. One decoded journal event, potentially a large retained checkpoint, can exceed the SQL page budget. KV buffers, the WAL, physical disk allocation and any results retained by the consumer require separate capacity.

Run `blood --frozen test graph/history_spill_tests.blood` for checkpoint replay, name reuse, atomic branch changes, revision bounds, early stop, cancellation, ownership and budget checks.
