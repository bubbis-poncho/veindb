# Branches, retrieval and live results from an embedded session

The C API, C++17, Go, Python and Rust clients share the same session operations.
The [Python proposal](python/proposal.py) changes a location and a relationship on
a branch, searches the proposed graph and observes the merge. The
[memory example](python/recall.py) looks up a correction at two revisions.
Both run from an [offline wheel](python/README.md).

## One writer and explicit publication

Use a connected writer with no active transaction. A detached snapshot reader,
a staged transaction or any outstanding optimistic transaction returns
`VEIN_CONFLICT` for operations 20–41. Ordinary queries retain their existing
rules. Each session owns its caches and at most 64 live watches. Closing a
session drops these resources. Named references survive close and reopen.

Take a named snapshot of main, fork from it, then edit and query the branch.
`diff` describes its delta from the pinned base. `compare` also reports
main-side changes and conflict details. A clean comparison is advisory.
The merge checks again, consumes the branch on success and publishes the
change as one revision. A conflict preserves both views for inspection.
Discard drops the named reference. Use the same call to drop an obsolete
snapshot once its branches are dealt with. See [branch storage and merge
rules](../docs/BRANCHES.md) for costs and validation.

## Wire contract

Call `vein_v2_call` using [vein.h](vein.h). The table omits the `VEIN_`
prefix. A dash means zero or an empty byte span. Send names and decimal
numbers directly as UTF-8 bytes, without JSON quotes. Structured values use
UTF-8 JSON. C++ and Rust accept JSON strings, Go accepts byte slices, and
Python encodes and decodes objects. All operations below return JSON byte
counts on success, including those returning a revision or a boolean.

| Operation | arg | input | args | JSON result |
|---|---|---|---|---|
| HEAD | — | — | — | Current revision and retained floor |
| NAME_SNAPSHOT | — | name | — | Main revision |
| BRANCH | — | new name | source reference | Main revision |
| EDIT_BRANCH | 0 restrict, 1 cascade | name | delta | Main revision |
| DIFF | — | name | — | Delta from base |
| COMPARE | — | name | — | named, main, schema_changed, conflicts |
| MERGE | — | name | — | Published revision |
| DISCARD | — | name | — | Main revision |
| HYBRID | — | request | named parameters | cached, revision, candidates, start, columns, rows |
| CHANGES | after revision | count | — | Array of complete changes |
| WATCH | — | request | positional SQL arguments | token, revision, initial |
| POLL | token | count | — | revision and delta, plus hits and cosines for vectors |
| UNWATCH | token | — | — | true |
| REMEMBER | — | memory | — | Published revision |
| RECALL | — | query | — | [Memory report](../docs/MEMORY.md) |
| RETAIN | new floor | — | — | Main revision |
| AS_OF | revision | vertex ID | — | Vertex, or status `VEIN_NOT_FOUND` |

A branch delta has a `batch` with vertices, edges and unlinks, a sorted
`deleted` array of distinct vertex IDs, and a nullable proposed `schema`.
Python's `edit_branch` takes these as individual keyword arguments.
Use `query` for [valid time and transaction time](../docs/BITEMPORAL.md),
including `SELECT name FROM Note ORDER BY id VALID AT ? AS OF REVISION ?`.

The input and args limits are 64 and 8 MiB respectively. Memory and lexical
search operations accept at most 1 MiB. Output is limited to 128 MiB per
reply. When the returned count exceeds capacity, immediately use `VEIN_COPY` on the same
session with a larger buffer. Serialize this pair. Repeating the original
operation can publish twice or skip a page. Reconcile a storage or ambiguous
write failure against the database before retrying. Never share handles
across a process fork or unload the library while sessions are open.

## Search and explain

Send an object with `sql`, `label`, and `options` containing `kind`,
`text_field`, `vector_field` and `dimensions`. Use `branch` for a named
snapshot or proposed state. Omit it for main. The default traversal is
inbound. Set `outgoing` to true for outbound edges. `text_weight` defaults
to 0.5. Pass exactly the named SQL parameters in a second object, e.g.
`{"q":[1,0],"root":90}`. See the [complete fixtures](workflow_fixtures.py).

Use `EXPLAIN ANALYZE` before the same statement to inspect graph visits,
filtering, scores and returned rows. The reported revision of a branch is its
base. Branch edits invalidate cached results without advancing main. A
session keeps separate projections for one main search and one named view.
The first main request scans stored vertices and charges each against
`max_examined`. Named search builds an exact flat projection of the
reconstructed view. Replay and temporary allocations can exceed the
retained byte estimate. See [branch search](../docs/BRANCHES.md).

## Watching changes

Open a watch once, consume its initial state, and poll pages of 1–1,024
complete journal revisions. Python exposes a context manager.

```python
with db.watch("ranked", sql="SELECT name FROM Note ORDER BY stamp DESC LIMIT 10") as w:
    print(w.initial)
    # Publish a batch or merge a branch using the same writer.
    page = w.poll(16)
    print(page["revision"], page["delta"])
```

| mode | Request fields | Initial result and incremental updates |
|---|---|---|
| rows | sql | ID and row pairs, then before and after rows |
| ranked | sql with ORDER BY and LIMIT | Ordered pairs, then row changes with old and new zero-based ranks |
| groups | SUBSCRIBE sql with GROUP BY and SUM | Group totals, then before and after sums and counts |
| join | SELECT with one JOIN and GROUP BY | Per-key counts and optional sums, then changed groups |
| count_join | SELECT COUNT(*) with an inner equality join | Unsigned count at seed and on every page |
| trails | MATCH with two fixed one-hop segments and RETURN COUNT(*) | Unsigned count at seed and on every page |
| neighbors | root, label, optional incoming | Sorted single-hop IDs, then added and removed IDs |
| vectors | kind, field, vector, optional ids, limit and min_cosine | Exact cosine hits, then changed IDs, current hits and cosine count |

SQL modes accept positional arguments. Search and watch budgets default to
1,000,000 examinations, 10,000 buffered rows and 64 MiB of logical data.
Set `max_examined`, `max_buffered_rows` and `max_bytes` on the request.
A tiny visible window can still need many candidates. See [watch costs](../docs/WATCH.md).
The vector seed uses direct ID probes when restricted. A poll can advance
without a visible change. Invalid counts and budget errors preserve the
cursor. If a single result cannot fit in the transfer limit, close the
watch and reseed with a narrower query. Stale and foreign tokens return
`VEIN_INVALID`.

To resume a feed across reopen, save the last processed revision alongside
the database identity. Call `changes(after, count)` and advance only after
processing the entire change. An empty page means the feed is caught up.
When retention overtakes a saved position the call returns `VEIN_CONFLICT`.
Reseed from current state and save its revision. Watch tokens are process
local and cannot be resumed after close. Retaining a newer floor can
permanently remove older history and may conflict with pinned references.

### Scalar count watches

Use the existing WATCH, POLL and UNWATCH operations. The two scalar
modes expose [join counts](../docs/COUNT_JOIN.md) and
[trail counts](../docs/TRAIL_COUNTS.md). The WATCH response has a numeric
`initial`. The POLL response contains `revision` and the absolute `count`
even for an unchanged result. Decode both as unsigned 64-bit integers.
Use positional arguments, in first-use order for named MATCH parameters.

```python
sql = "MATCH (a:Author)-[:PartOf]->(t:Topic)<-[:PartOf]-(b:Author) RETURN COUNT(*)"
with db.watch("trails", sql=sql) as w:
    print(w.revision, w.initial)
    page = w.poll(16)
    print(page["revision"], page["count"])
```

### Grouped joins

See the [native join contract](../docs/JOIN_WATCH.md) for accepted shapes, memory accounting and recovery.

Use mode `join` with a plain `SELECT`. The first kind has a foreign key
pointing to the second kind's `id`. Group by a scalar field of the second
kind. Select that key, `COUNT(*)` and optionally `SUM` of a field from
the first kind, in that order. Bind positional filters on either kind
when opening the watch. An unsupported plan such as a self-join,
`ORDER BY`, a finite `LIMIT` or a join on two properties returns `VEIN_INVALID`.

```python
sql = ("SELECT Author.name, COUNT(*), SUM(Note.stamp) "
       "FROM Note JOIN Author ON Note.author = Author.id "
       "WHERE Note.stamp >= ? GROUP BY Author.name")
with db.watch("join", sql=sql, args=[1]) as joined:
    print(joined.initial)
    db.merge("draft")  # The draft adds one qualifying note.
    print(joined.poll(1))
```

In the [shared fixture](workflow_fixtures.py), the initial result is
`[{"key":"west","total":{"count":1,"sum":1}}]`. The merge produces this page.

```json
{"delta":[{"key":"west","before":{"count":1,"sum":1},"after":{"count":2,"sum":3}}],"revision":3}
```

Use the same request object `{"mode":"join","sql":"…"}` and arguments
`[1]` with [C](workflows.c) `VEIN_WATCH`, [C++](smoke.cpp) and
[Rust](rust/src/main.rs) `watch`, or [Go](go/vein_test.go) `Watch`.
Group keys retain their scalar JSON types, including null. Preserve
64-bit integers when decoding. A null endpoint means the group was
absent. A present group always reports a count, including rows with a null
amount. Its sum is null if omitted or if every contributing amount was
null. Non-null amounts and published sums must fit signed 64-bit integers.

Each poll reports only groups whose totals differ between the two
revisions, sorted by group key. A missing parent contributes nothing
until it appears. Budget for eligible rows on both sides, including
unmatched parent IDs and foreign keys, plus per-key subtotals and groups.
The seed visits every vertex. A poll charges every vertex write and
removal on the page, including unrelated changes. On a work limit error,
retry with fewer revisions. If a single revision or the retained state
exceeds the budget, create a fresh watch with a larger allowance.

## Storage and retrieval

Open a configured writer with C `vein_v2_open_with(path, path_len, options, options_len)`,
C++ `session(path, options)`, Go `ConnectWith`, Rust `connect_with` or Python
`connect(options=...)`. Pass [DatabaseOptions](../docs/STORAGE.md) as JSON
(a dictionary in Python). Omitted fields use the engine defaults, including
ordinary reads. The existing no-options session open uses mappings.

These operations require an idle writer. Use COPY on a short output buffer.
Only retry a write after reconciling its outcome.

| Operation | Python, C++ and Rust method | Go method | Input and JSON result |
|---|---|---|---|
| 37 STORAGE_STATS | storage_stats | StorageStats | No input. Returns owner I/O and descriptor counters. |
| 38 MAINTAIN | maintain | Maintain | No input. Flush, compact and collect dead blobs synchronously. Returns counters. |
| 39 APPEND_GROUPS | append_groups | AppendGroups | Array of arrays of vertices. Returns final revision. |
| 40 VECTOR_SEARCH | vector_search | VectorSearch | Object with options, query, policy and optional max_bytes and max_examined. Returns cached, hits and work. |
| 41 LEXICAL_SEARCH | lexical_search | LexicalSearch | Object with config, query and optional filters. Returns an array of hits. |

Append one to 1,024 nonempty groups of unnamed vertices to an unindexed
store without column constraints. IDs must strictly increase across the
whole request and exceed every live ID. The encoded frame budget is 8 MiB.
A group is a single revision. All groups commit in one stable frame.

For vector search, pass the [search configuration](../docs/SEARCH.md)
as JSON. Set query.ef to zero and choose the policy explicitly. The default
empty policy uses exhaustive full precision. The default projection budget
is 64 MiB. On a cold build, max_examined limits the number of vertices
visited across all kinds and defaults to one million. A cache hit needs
no reconstruction and consumes no build examinations. Branch search continues to use the hybrid workflow.

On main after 0.5.0, use `"storage": "Packed"` in options and
`"mode": "BoundedExact"` in policy for [exact packed bounds](../docs/PACKED_BOUNDS.md).
Inspect `work.source_reads` and `work.pruned` to see how many full records
were read or skipped. The cache holds one projection per session.

## Lexical search

Search the current committed main revision on an idle writer. Each session
has one lexical cache, separate from its hybrid and vector caches. Unmerged
edits stay on the branch. A successful merge or record edit changes the
main revision, so the next search has to reflect the new data.

Pass the following object as the input to `VEIN_LEXICAL_SEARCH` with arg
zero and args empty. The C++, Go and Rust methods take the same JSON.
In Python pass `db.lexical_search(**request)` with a dictionary.

```json
{
  "config": {
    "kind": "Note",
    "options": {
      "fields": [{"name": "title", "weight": 2.0}, {"name": "body"}],
      "analyzer": "Unicode",
      "positions": true
    }
  },
  "query": {
    "text": "blue book",
    "mode": "All",
    "phrases": ["blue book"],
    "exclude": "draft",
    "limit": 5,
    "snippet_bytes": 128
  },
  "filters": [{"field": "category", "value": "city"}]
}
```

Fields name string properties. The default weight is 1.0, analyzer
`Legacy`, mode `Any` and limit 10. Positions are optional. Without them, the engine rechecks token order in the stored text.
Set `query.ids` to an array of allowed unsigned vertex IDs. An empty
array admits no hits. Omit the field for unrestricted IDs. The optional
`filters` array requires every listed string property to equal its value
before admitting a hit to the top results. Send plain string values without additional JSON quoting.

Each hit has `id`, `score` and `snippets`. Snippets are disabled unless
`snippet_bytes` is positive. Each snippet contains `field`, `text`, the
UTF-8 byte offset `start` in the original property and a list of
`matches`. Each match has half-open byte offsets `start` and `end`
relative to the snippet text. In Python, slice
`snippet["text"].encode("utf-8")[match["start"]:match["end"]]`
before decoding.

The encoded request limit is 1 MiB and the response limit is 128 MiB.
Use `VEIN_COPY` for a short buffer. The following limits apply to
operation 41. The first six default to the ceiling shown. A smaller
budget can reject a request with `VEIN_LIMIT` and no partial results.
Malformed input returns `VEIN_INVALID`.

| Request field | Ceiling |
|---|---:|
| config.max_examined | 1,000,000 |
| config.options.max_docs | 1,000,000 |
| config.options.max_bytes | 268,435,456 |
| query.max_postings | 10,000,000 |
| query.max_candidates | 1,000,000 |
| query.max_bytes | 67,108,864 |
| query.limit | 10,000 |
| query.snippet_bytes | 65,536 |

The byte budgets cover logical index and query data. Account separately
for session state, temporary allocations and JSON transfer buffers.
