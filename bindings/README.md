# VeinDB embedded bindings

Use the [session workflow guide](WORKFLOWS.md) for branch previews, lexical
search, hybrid SQL, temporal reads, live queries, change feeds and agent
memory in all five languages. The [Linux Python wheel](python/README.md) bundles the shared library.

## ABI v1

The [public header](vein.h) declares six versioned C symbols. These calls use the native Blood database in the application process. Each call opens a database owner, executes one operation and closes it. This keeps ownership unambiguous in languages with different memory management. It also incurs the cost of opening the store on every call. There are no persistent handles, cursors, or multi-call transaction sessions in v1.

From the workspace root on Linux x86-64, run the disposable verification with `scripts/abi-check`. It builds a release shared object, checks that the compiler-generated and public declarations agree, then runs C, C++, Python, Go and Rust clients on separate new stores. To retain a library for your own application, run the following command.

```sh
blood --frozen build vein_abi --release --emit cdylib --emit-header runtime.h -o libvein.so
```

Include `bindings/vein.h` from C. Link with `-L. -lvein` and provide an appropriate dynamic library search path. The generated runtime header also includes the Blood thread and trap diagnostics. See [smoke.c](smoke.c) for a complete caller. ABI v1 fixes the exported symbol signatures, status values, and the request and response shapes below. The storage format and SQL implementation have independent versions.

## Call contract

- Check `vein_v1_version() == 1`. Every slice is a pointer plus a byte length. Text is UTF-8. Never pass an overlapping writable output buffer. No pointer outlives the call. A null pointer with zero length is valid.
- `create` requires a fresh directory under an existing parent. Use trusted local paths only. Directory names are nonempty, free of NUL bytes and at most 4,096 bytes.
- `batch` takes one nonempty JSON object of vertex upserts, edge upserts and edge removals. Each vertex includes id, kind, name and props. Each edge includes src, dst, label and props. Properties are JSON object **strings**. Supply arrays even for empty sections. Endpoint validation and index updates occur in the same commit.
- `get` returns the JSON vertex for an unsigned 64-bit ID. `query` takes a supported SELECT, MATCH or EXPLAIN statement and a JSON array with positional values for question marks. Bind null, booleans, integers and strings. The result is a JSON object with a columns array and an array of rows. The engine's default query limits apply.
- Create and batch return 1 for success. For reads, a positive return is the exact JSON size excluding any terminator. If the count exceeds capacity, the buffer stays untouched. Resize and call again. A new read can observe a later commit. Each higher-level binding caps output at 128 MiB and makes at most four attempts.
- Negative values are the named errors in the header. A zero return signals a trapped call. Stop using the affected process after a trap. Treat ambiguous writes, including storage or close failures, as requiring reconciliation by stable ID before retry. The error codes carry no untrusted error text.

## Prepared batch reads

Use `vein_v1_query_many` or Python's `db.query_many("SELECT value FROM Item WHERE id=?", [[7], [9]])` for repeated indexed lookups. Each attempt uses one mapped owner and one prepared single-source SELECT. All argument sets see the same revision. Results are an array of the usual JSON result objects in argument order. A failure returns no partial payload.

Pass 1–4,096 argument arrays within 8 MiB of request data. The operation shares the one-million examined-record budget and caps the combined JSON response at 64 MiB. Individual statements also obey the ordinary query limits. Repeating the operation with a larger buffer may open a newer revision. Use the single query API if the address space cannot accommodate mapped immutable files.

## Language bindings

| Language | Client |
|---|---|
| C++17 | [vein.hpp](vein.hpp) uses exceptions with numeric statuses and returns JSON strings. |
| Python | [vein.py](vein.py) uses ctypes, dictionaries and lists. |
| Go | [go/vein.go](go/vein.go) uses cgo and byte slices. Supply the library search path when building and running. |
| Rust | [rust/src/lib.rs](rust/src/lib.rs) uses a small safe wrapper around the ABI with no extra crates. |
| Bun / TypeScript | [@veindb/bun](bun/README.md) uses native `bun:ffi` over all 41 ABI v2 ops with `Symbol.dispose` and full TypeScript types. |

```python
from vein import Store
db = Store("./libvein.so", "./new-catalog")
db.create()
db.batch(vertices=[dict(id=7, kind="Item", name="book", props='{"price":42}')])
print(db.query("SELECT name FROM Item WHERE price >= ?", [40]))
```

The Python module lives in `bindings`. Set `PYTHONPATH=bindings` when running the example from the workspace root.

## ABI v2 persistent connections

Create a store with v1 or Blood, then open a session on the existing directory. The Linux library includes a small pthread bridge. Each open writer has a single linear Blood owner on its worker thread. IDs are local to the loaded library. Use a separate snapshot per concurrent reader. Close every session before unloading the library. Do not share open handles across a process fork.

```python
with db.connect() as writer:
    writer.begin()
    writer.stage(vertices=[dict(id=7, kind="Item", name="book", props="{}")])
    assert writer.get(7)["name"] == "book"
    writer.commit()
    with writer.snapshot() as reader:
        assert reader.query("select name from Item where id=?", [7])["rows"] == [["book"]]
    for row in writer.rows("select id,name from Item order by id", page_size=128):
        print(row)
```

- The [C header](vein.h) defines operations and return codes. Open returns a positive ID. Begin, stage, commit, rollback, cursor setup and close return 1 for success. Close rolls back pending work. A validation failure in stage leaves earlier operations intact. Commit validation errors leave the transaction editable. A transaction accepts at most 65,536 operations and 64 MiB total input across successful stages, including overwritten records. Reconcile ambiguous storage errors before retry.
- GET includes pending changes. QUERY and CURSOR on the writer require an idle transaction. SQL parameters are limited to 8 MiB. A cursor supports single-source SELECT in ascending ID order, with or without explicit ORDER BY id. It seeks past the last delivered ID. Fetch 1–10,000 rows with NEXT. An empty page means end of stream. A new cursor replaces the previous one. A later data commit makes the cursor stale.
- Read operations return JSON byte counts. If the count exceeds capacity, immediately call COPY with sufficient space. The result remains available until a successful copy or the next operation. Calls on one handle have a single result slot. Serialize a request and its COPY together. Another simultaneous call can return LOCKED. The higher-level clients handle result resizing. Use separate handles for independent operations.
- SNAPSHOT captures committed vertices even during a transaction. The new reader can GET and execute single-source SELECT after the writer changes or closes. Capture scans up to one million vertices and 64 MiB of encoded records while the writer waits. Transfer and result buffers are capped at 128 MiB each. Decoded values, serialization, threads and runtime memory are additional. Use native MVCC pins, cursors or streaming queries when a detached copy is too large.
- WATCH on an idle writer tracks rows, ranked windows, grouped totals, [grouped joins](WORKFLOWS.md#grouped-joins), neighbors or vector hits. Poll complete revisions with POLL and release the token with UNWATCH.

See [C](smoke.c), [C++](smoke.cpp), [Python](smoke.py), [Go](go/vein_test.go) and [Rust](rust/src/main.rs) for runnable examples. C++ and Rust release owners on drop. Use explicit close to check errors. Python uses context managers and Go uses Close.

## Optimistic transactions on a shared writer

For point reads and writes, share one session across clients and start an independent [optimistic transaction](../docs/transaction.md#overlapping-optimistic-transactions) per client. The session lock covers one request, including a possible COPY. Parallel clients can do work between requests. A transaction pins its view without materializing a complete image.

```python
with db.connect() as writer:
    with writer.optimistic() as a, writer.optimistic() as b:
        row = a.get(7)
        b.stage(vertices=[dict(id=8, kind="Item", name="pen", props="{}")])
        b.commit()
        assert a.get(7) == row
        a.commit()
```

Python context exit rolls back uncommitted changes. A conflict raises `vein.Error` with status -13. Retry the whole unit from a new transaction after the old one exits. Storage errors require reconciliation. Keep one transaction per thread and close the writer after all clients finish. Avoid mixing exclusive BEGIN with optimistic transactions.

The C operations TX_BEGIN, TX_GET, TX_STAGE, TX_COMMIT and TX_ROLLBACK use the existing v2 call and result protocol. Pass the positive token as `arg`, and for TX_GET pass the unsigned ID as decimal UTF-8 bytes in `input`. TX_STAGE takes ordinary batch JSON. The writer owns the token, which expires on successful commit, rollback or writer close. Serialize each request together with any COPY. C++ and Go sessions provide that lock internally. Rust callers can share `Arc<Mutex<Session>>` and lock for each operation.

| C operation | C++ and Rust session method | Go session method |
|---|---|---|
| VEIN_TX_BEGIN | begin_optimistic | BeginOptimistic |
| VEIN_TX_GET | optimistic_get | OptimisticGet |
| VEIN_TX_STAGE | optimistic_stage | OptimisticStage |
| VEIN_TX_COMMIT | optimistic_commit | OptimisticCommit |
| VEIN_TX_ROLLBACK | optimistic_rollback | OptimisticRollback |

## Optional write reservation

Call `writer.reserve_writes(65536)` in Python, C++ or Rust, `writer.ReserveWrites(65536)` in Go, `writer.reserveWrites(65536)` in Bun, or `VEIN_RESERVE_WRITES` with the byte count in `arg` in C. The idle writer reserves 1 to 8,388,608 bytes in its current write log. This is explicit and applies to that log only. A second request on the same log returns EXISTS. Begin transactions after reservation. An open exclusive transaction, outstanding optimistic token or read-only session causes CONFLICT. Reservation does not change application commit boundaries.

## Bun (`@veindb/bun`)

`@veindb/bun` lives in [bindings/bun](bun/README.md) and wraps ABI v1 and all 41 ABI v2 operations via native `bun:ffi` with full TypeScript types, automatic `VEIN_COPY` buffer resizing, and `Symbol.dispose` cleanup.

```ts
import { VeinDb } from "@veindb/bun";

using db = VeinDb.open("./new-catalog", { create: true });
db.batch({ vertices: [{ id: 7, kind: "Item", name: "book", props: { price: 42 } }] });
console.log(db.sql("SELECT name FROM Item WHERE price >= ?", [40]));
```

Point `VEIN_LIB_PATH` at your built `libvein.so` (or drop it at the repo root / `prebuilds/<platform>-<arch>/`), then run:

```sh
VEIN_LIB_PATH="$PWD/libvein.so" bun test bindings/bun/tests/ examples/opencode-vein-memory/
```

See [examples/opencode-vein-memory](../examples/opencode-vein-memory/README.md) for a ~100-line reference OpenCode agent memory plugin using `@veindb/bun`.
