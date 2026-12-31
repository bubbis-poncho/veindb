# Distinct opposite vertices of a four-cycle

This experimental Blood operator answers a set query. For example, find
distinct pairs of a source file A and a test file C that changed in a common
commit B and have a common path attribute D. Store the four relationships
with these directions.

| Field | Edge | Example label |
|---|---|---|
| `ab` | A → B | `SourceChange` |
| `cb` | C → B | `TestChange` |
| `cd` | C → D | `TestAttribute` |
| `ad` | A → D | `SourceAttribute` |

```blood
let q = vein.CycleQuery {
    ab: "SourceChange", cb: "TestChange",
    cd: "TestAttribute", ad: "SourceAttribute",
}
let pairs: Vec<Vec<u64>> = []
let report = db.cycle_each(q, vein.CycleBudget {}, { _ => false }, { a, c =>
    pairs.push([a,c])
    true
})?
```

A pair qualifies when at least one B and at least one D witness the two
connections. The operator reads committed adjacency keys. Labels define
the four roles. There are no kind or property filters. Each ordered pair
`(a,c)` appears once in ascending unsigned lexicographic order, regardless
of how many commits or attributes qualify. Labels may repeat, vertices may
coincide, and the same stored relationship may witness multiple positions.
Even a single self-loop qualifies if all four labels match it. These set
semantics are separate from the edge-unique trails in [MATCH](pattern.md).
There is no SQL or MATCH syntax for this operator.

## Choosing the work

Every in-memory strategy builds both directions of all four input relations.
The work includes repeated scans if multiple fields specify the same label.
Assign `CycleQuery.plan` to compare the following physical strategies.

| Plan | Action |
|---|---|
| `.Expand` | Enumerate A,B,C triples and scan each C's D neighbors, probing the A,D relation for closure. |
| `.Intersect` | Project both two-hop paths to distinct A,C pairs and intersect the sets. |
| `.ProbeB` | Project through B. For each distinct A,C candidate, probe the shorter D list against the other list until a witness is found. |
| `.ProbeD` | Project through D, then probe the B lists in the same way. |
| `.Group` | Group A and C witnesses separately by B,D. Expand the products only for common B,D groups and deduplicate the result. |
| `.Auto` | Choose among ProbeB, ProbeD and Group from the observed degrees. This is the default. |

For a shared corner B, multiply its counts of A and C neighbors. Summing
those products gives the number of two-hop candidates before deduplication
for ProbeB. The same calculation through D scores ProbeD. For Group,
sum the products of B and D degrees at each A and each C. Auto chooses
the smallest score, breaking ties in the table order among those three
plans. Scores saturate at the maximum unsigned 64-bit value and guide
selection only. They leave out later probes, deduplication, sorting and
the expansion of common groups. A low score guarantees neither the fastest
runtime nor a fit in memory.

The [projected four-cycle in the paper](https://arxiv.org/html/2612.09217v2#S1.SS2)
motivated this fixed query. These five operators use ordinary joins and
observed degrees. The paper's multi-stage Tornado algorithm and its
complexity guarantees are outside this prototype.

## Explicit disk execution

When input indexes, candidates or results would exceed the memory budget,
choose disk execution before running the query. Supply an unused scratch
path inside a trusted writable parent, separate from the database directory.

```blood
let budget = vein.CycleBudget {
    max_bytes: 4096,
    max_examined: 5000000,
    max_spill_bytes: 16777216,
}
let count: u64 = 0
let report = db.cycle_spill_each(path, q, budget, { _ => false }, { _, _ =>
    count += 1
    true
})?
```

Disk execution accepts `.Auto` and `.Expand`, reports `.Expand`, and
uses the existing forward and reverse indexes. Other requests fail with
`Error.InvalidRecord`. It reads each of the first three arms in pages,
stopping the last scan after the first D witness for an A,B,C triple.
A disposable key-value store deduplicates results by a tag and two
big-endian IDs. Scanning the resulting keys delivers sorted pairs.
No candidate set or complete result needs to reside in memory.

Only the disposable store uses asynchronous writes. Its contents are
flushed before delivery and are never reused for recovery. The source
database keeps its configured durability.

Scratch creation is exclusive. An existing path yields
`Error.AlreadyExists`. The executor closes the scratch handle and removes
the directory on completion. Errors and cancellation trigger best-effort
cleanup. An interrupted process or a filesystem failure can leave disposable
data. Disk execution also propagates `std.sys.IoError`.

## Budgets, progress and observations

Both methods return `CycleStats` on success. A work or payload limit returns
`Error.TooLarge`. Neither method silently restarts another strategy.
Budget failures during construction, deduplication or sorting precede
delivery. Return false from the pair callback to stop delivery successfully
with `stopped` set. A true cancellation callback raises `QueryCancelled`.
Already delivered pairs remain observable if execution later fails.

- `max_examined` defaults to 1,000,000 logical work units. One unit covers
  one input entry read, scored key, driving lookup, candidate emission,
  membership probe or in-memory sort comparison. A binary search counts
  as one probe. The limit covers work before delivery. Polling occurs at
  entry, during work in batches of 64 or after a disk page, and before
  each pair. The cancellation callback sees `QueryStats` with `.Scan`,
  the work count, the known distinct result count and rows delivered.
- `max_bytes` defaults to 64 MiB of logical live payload. The in-memory
  path charges 16 bytes per adjacency group plus eight per neighbor, in
  each direction. Each B,D group costs 24 bytes plus eight per witness.
  Every distinct candidate or output pair costs 16 bytes in a set. After
  the input and candidate structures leave scope, a second 16 bytes per
  output pair is charged for the in-place sort vector alongside the set.
- The disk path uses up to three pages of 16-byte entries, each capped at
  the smaller of 128 and `max_bytes / 48`. It requires at least 48 bytes.
  `max_spill_bytes` defaults to 1 GiB and covers 18 logical bytes per
  unique result key and value. Duplicate attempts do not rewrite keys.
  File framing, WAL and compaction can require additional space.
- Logical bytes exclude allocator slack, hash bucket capacity, collection
  headers, cursor keys, individual working records, storage-engine buffers
  and memory retained by the caller. Scratch uses a 64 KiB memtable and
  two block-cache slots. Measure process memory and disk use separately.

| Observation | Meaning |
|---|---|
| `plan` | The physical plan executed. |
| `inputs`, `build_ns`, `input_bytes` | Input adjacency entries read, elapsed index construction time and retained logical input bytes. Disk counts repeated reads and uses zero for index construction time and bytes. |
| `score_b`, `score_d`, `score_group` | First-expansion estimates for in-memory Auto. Zero for forced plans and disk. |
| `examined`, `candidates`, `probes` | Work charged, generated intermediate records and logical membership tests. Group candidates include group witnesses and emitted products. Disk probes include scratch existence checks. |
| `duplicates` | Rejected repeated insertions into candidate and output sets, or repeated scratch keys. |
| `distinct_pairs`, `returned`, `stopped` | Complete result cardinality, callbacks made and whether delivery stopped at the caller's request. |
| `peak_bytes`, `hash_bytes`, `dedup_bytes`, `sort_bytes` | Peak live logical payload, peak logical hash entries, peak pair-set payload and sort vector bytes. These overlap and should not be added together. |
| `spill_bytes` | Cumulative logical scratch writes, zero in memory. |

[Regression tests](../graph/cycle_tests.blood) cover all two-vertex
single-label relations, multiple witnesses, maximum IDs, missing labels,
a skewed 16,900-pair result, cancellation, limits and scratch cleanup.
