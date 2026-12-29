# In-process transactions

Move a database into one exclusive writer. `put_vertex`, `put_edge` and `unlink(src, label, dst)` stage operations. The latest operation on an identity wins. `vertex`, `resolve` and `edge` see staged values first. Uniqueness and endpoint checks use the final batch so a rename pair can swap names. An ambiguous lookup between the two renames fails with Duplicate.

```blood
let tx = db.begin()
{
    errdefer tx.close_quiet()
    tx.put_vertex(vein.Vertex { id: 8, kind: "File", name: "a" })?
    let mark = tx.savepoint()
    tx.put_vertex(vein.Vertex { id: 8, kind: "File", name: "b" })?
    tx.rollback_to(mark)?
    tx.commit()?
}
let owner = tx.rollback()
owner.close()?
```

A savepoint stores offsets into the pending logs and a unique token. Rollback retains the target and discards later marks. Foreign and expired marks fail with kv.Error.Usage. Commit publishes once through the same transaction boundary as ordinary batches. Success clears all marks and starts a fresh batch on the same writer. Validation errors leave pending data intact for correction or rollback. On a storage failure, release and reopen the database to reconcile before retrying. `rollback()` consumes the writer, discards pending data and returns the owner. The transaction log grows with staged edits, including overwritten values. Keep transactions bounded.

`db.snapshot()` pins one kv sequence. Use `db.vertex_at(pin, id)`, `db.resolve_at(pin, kind, name)` and `db.edge_at(pin, src, label, dst)` for that same view. Multiple pins can coexist across writes, flushes and compaction. Access is serialized through the owning database. Return pins promptly with `db.release_snapshot(move pin)`. Success returns Ok. A foreign handle returns Err carrying the same linear pin for release by its actual owner. If that owner has already closed, call `pin.release_closed()`. These pins are process-local. See the MVCC test in [transaction_tests.blood](../graph/transaction_tests.blood) for two simultaneous reader versions.

## Readers and resumable queries

A writer can use `tx.stage(batch)` for atomic validation of all newly staged records and `tx.reset()` to discard the complete overlay without releasing ownership. Final constraints still run at commit. Read a committed image with `tx.committed_image(budget)` or `db.read_image(budget)`. The image holds detached vertices in ID order for point reads and single-source queries. Each reader owns a copy. The budget limits examined records, vertex count and encoded input bytes. A capture requires a scan. After capture, queries run independently of the writer. [The session smoke test](../bindings/smoke.py) exercises independent reader threads through commits and close.

For large results use a streaming callback or a seek cursor. Prepare and bind a single-source SELECT with implicit or ascending ID order. Call `let cursor = tx.cursor(bound)?`, then repeat `tx.fetch(mut cursor, budget)?` until the rows are empty. Each page has separate work and byte limits. The cursor accounts for the original LIMIT across pages. It reads committed data only. Another owner or a changed revision causes Conflict. A failed page leaves the cursor in place. See [the boundary tests](../graph/session_tests.blood) and [the C session API](../bindings/README.md).

## Overlapping optimistic transactions

A writer can host up to 64 transactions at once. Each token pins a committed KV sequence. Its overlay holds only staged vertices, edges and unlinks. The owner tracks point reads by ID, including misses. Creating a token takes no table scan, image copy or additional thread.

```blood
let writer = db.begin()
defer writer.close_quiet()
let a = writer.begin_optimistic()?
let b = writer.begin_optimistic()?
let old = writer.optimistic_vertex(a, 7)?
writer.stage_optimistic(b, vein.Batch {
    vertices: [vein.Vertex { id: 8, kind: "File", name: "independent" }],
})?
writer.commit_optimistic(b)?
assert writer.optimistic_vertex(a, 7)? == old
writer.commit_optimistic(a)?
```

- A token reads its own staged values and the pinned version of every other vertex. Calls on the ordinary owner see committed data. SQL, cursor and snapshot calls on the owner are separate from the token's reads. Token reads support vertex IDs only. The exclusive writer's savepoints and edge reads remain available outside optimistic transactions.
- At commit the writer compares the pinned bytes with current bytes for every vertex read or written, every changed outgoing edge, the endpoints of inserted edges, and the catalog for a writing transaction. An intervening change that restores identical bytes passes this comparison. Validation and publication share the linear owner, so another publication cannot intervene. Disjoint edits can both commit, while read dependencies prevent write skew. A successful read-only commit validates its dependencies without advancing the revision.
- Final uniqueness, endpoint, schema and index validation uses the ordinary batch commit. Staging the same key repeatedly preserves only its last operation. Unlinks are applied after edge upserts within a single stage. A failed stage leaves earlier edits intact. A failed validation retains the token. On conflict, call `rollback_optimistic(token)` and retry the entire transaction from a fresh token. On ambiguous storage failures, close and reconcile before retrying.
- Limits apply across all active tokens on a writer. Up to 65,536 distinct vertex reads across tokens, 65,536 staged operations and 64 MiB of staged logical data are accepted. Each operation charges the IDs (8 bytes each), kind, name, label and property bytes, including overwritten values. Budgets are released on commit or rollback. Allocator overhead, temporary serialization and older KV versions retained by pins are additional. Finish tokens promptly, especially during sustained writes or compaction.
- Hand out a separate token to each client. The caller serializes access to the linear owner for each request. Client computation and transaction lifetimes can overlap, while storage requests and durable publication are serialized. Closing the writer, including `writer.rollback()`, discards outstanding tokens and releases their pins.

See [native tests](../graph/optimistic_tests.blood) and [threaded clients](../bindings/smoke.py).

### Optional WAL reservation

Call `writer.reserve_writes(bytes)` with 1 to 8,388,608 bytes before starting work. This forwards to `Database.reserve_writes` on a clean writer. Pending vertices, edges, savepoints or optimistic tokens cause Conflict. The reservation belongs to the active log and a second reservation on that log returns AlreadyExists. The session ABI exposes the [same opt-in](../bindings/README.md#optional-write-reservation).
