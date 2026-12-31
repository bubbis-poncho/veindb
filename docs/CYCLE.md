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
For a third shared condition, see [composing three witness checks](JOIN-SIX.md).

## Choosing the work

All in-memory plans read the four relations on every call. The work
includes repeated scans if multiple fields specify the same label.
The original plans index both directions. Packed builds specialized
indexes whose size depends on the distribution of targets.
Assign `CycleQuery.plan` to compare the following physical strategies.

| Plan | Action |
|---|---|
| `.Expand` | Enumerate A,B,C triples and scan each C's D neighbors, probing the A,D relation for closure. |
| `.Intersect` | Project both two-hop paths to distinct A,C pairs and intersect the sets. |
| `.ProbeB` | Project through B. For each distinct A,C candidate, probe the shorter D list against the other list until a witness is found. |
| `.ProbeD` | Project through D, then probe the B lists in the same way. |
| `.Group` | Group A and C witnesses separately by B,D. Expand the products only for common B,D groups and deduplicate the result. |
| `.Packed` | Intersect two sets of C neighbors per A using sparse lists of 64-bit words. Store only nonempty result words. |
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
motivated this fixed query. The physical plans use ordinary joins and
observed degrees. The paper's multi-stage Tornado algorithm and its
complexity guarantees are outside this prototype.

## Packed execution

Set `plan: .Packed` in the query above to opt in. If your Blood code
matches `CyclePlan` exhaustively, include a case for the new variant.
Auto retains its original choices. The two plans can admit different
requests under the same limits, so measure budgets as well as elapsed
time.

Packed keeps the two outgoing lists for each A. It reads C → B in
unsigned C order and assigns consecutive ranks to the distinct C IDs.
A C missing from this scan cannot satisfy the query. The C → D scan
reuses the same ranks, ignoring unranked IDs. The largest unsigned ID
can therefore be the only rank in a tiny query. Each B and D has a
list of occupied words. A word holds up to 64 target ranks.

For each A in ascending order, Packed unions the words reachable
through B. It keeps only the bits also reached through D. Repeated
witnesses set the same bits. At up to 512 ranked targets it checks
every word. Above that it tracks and sorts the positions touched by
the first union. It stores each nonempty result word with its A and
word position, accumulating the set-bit count before delivery. Reading
the lowest set bit first and translating the rank back to the original
ID gives ordered pairs without a global pair sort.

The rank dictionary and all word lists live only for this call.
Reopening the database or committing new edges requires no index
maintenance. Results still have to fit in the requested budget.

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
- `max_bytes` defaults to 64 MiB of logical live payload. The original
  plans charge 16 bytes per adjacency group plus eight per neighbor, in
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

### Packed accounting

Each input entry costs one work unit. A source ID costs one unit to
copy and one to visit. Initializing a pair of scratch words costs one
unit, as does inspecting and clearing one position for a source.
Each posting-list lookup, word read, sort comparison and nonempty
word staged costs one unit. Delivering the set bits is outside
`max_examined`, with a cancellation check before each pair.
For Packed, `candidates` and `probes` count first- and second-side
posting words respectively. `duplicates` counts rejected set insertions
and stays zero because unions merge duplicate bits directly.

| Packed observation | Meaning |
|---|---|
| `ranked_c`, `rank_bytes` | Distinct C → B sources. Each uses 24 bytes for a rank mapping and the reverse ID. |
| `source_bytes` | Forward A lists, 16 bytes per group and eight per neighbor. |
| `posting_words`, `posting_bytes` | Occupied words across B and D lists. Charge 16 bytes per list and 16 per occupied word. |
| `scratch_bytes` | Eight bytes per A in A → B, plus 16 bytes per group of up to 64 ranked C IDs. Above 512 targets reserve eight more bytes per group for the touched positions. |
| `output_words`, `result_bytes` | Nonempty result words staged at 24 bytes each. |
| `starts_b`, `starts_d`, `empty_rows` | Numbers of rows driven from each side and sources from A → B with no answer. Packed drives from B for sources present on both sides. A row can start and still be empty. |
| `lists_read`, `words_read` | Posting-list lookups including misses, and logical word reads across both sides. |
| `sort_comparisons` | Comparisons while sorting sources and touched positions. |
| `score_reads`, `binary_probes` | Reserved for comparisons of experimental routing policies. Both are zero for the public Packed policy. |

These observations stay zero on other plans. Packed `input_bytes` sums
`source_bytes`, `rank_bytes` and `posting_bytes`. Add `scratch_bytes`
and `result_bytes` to obtain `peak_bytes`. The largest single sort
vector is reported in `sort_bytes` and already included in scratch.

[Regression tests](../graph/cycle_tests.blood) cover all two-vertex
single-label relations, multiple witnesses, maximum IDs, missing labels,
a skewed 16,900-pair result, cancellation, limits and scratch cleanup.
[Packed tests](../graph/cycle_packed_tests.blood) include two-label
literal enumeration, word boundaries, malformed adjacency, mutation,
reopen, disk comparison and exact work and payload limits.
