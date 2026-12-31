# Counting trails between two known vertices

To count the technologies that two projects share, bind both project IDs
and ask for one [two-hop count](TRAIL_COUNTS.md).

```blood
let query = vein.Pattern.prepare(r#"MATCH (a:Project)-[:Uses]->(t:Tech)<-[:Uses]-(b:Project) WHERE a.id = $a AND b.id = $b RETURN COUNT(*) AS shared"#)?
let bound = query.bind([.UInt(7), .UInt(19)])?
let result = db.pattern(bound, vein.QueryBudget {})?
```

`Database.pattern` and `Database.read` choose a primary plan when the only
two predicates are equalities binding the two outer IDs to unsigned or
nonnegative signed integers. Both segments must each cover exactly one hop.
The two labels can differ and either segment can run in either direction.
Aliasing the paths, edges or result leaves the plan unchanged.

The result is one unsigned integer. Absent endpoints, an endpoint of the
wrong kind and an empty intersection all produce zero. Each common middle
ID contributes one if its vertex has the requested kind and the two edges
have distinct stored identities. With equal outer IDs and the same label,
traversing a relationship out and back contributes zero. Going around a
two-edge cycle is valid. Following a single self-loop twice is forbidden.

Additional predicates, including filters on the middle vertex or either edge,
use the general count scan. See [listing shared neighbors](#listing-shared-neighbors)
for middle-ID rows.
`Database.pattern_until` always uses the scan for a count so callbacks retain
per-input cancellation and progress. For counts that track changes as they
commit, see [watch_trails](TRAIL_COUNTS.md#following-commits).

## Reusing an existing projection

When queries repeatedly count through the same relation, keep a
`DynamicProjection` for the direction from **each outer vertex toward
the middle**. Both `Uses` arms in the example are outgoing from the projects.

```blood
let uses = db.dynamic_project("Uses", .Out)?
let answer = db.pattern_projected(bound, uses, vein.QueryBudget {})?
// After another commit, refresh before querying again.
db.refresh_projection(mut uses)?
let current = db.pattern_projected(bound, uses, vein.QueryBudget {})?
```

The projection must belong to this open database and match its current
revision. Otherwise the call fails with `Error.Conflict`. A compatible
projection with a clean baseline lets the query merge two rows of the
compressed sparse row index directly. Vertex kinds still come from the
current store. A direction or label mismatch, a pending overlay or a
different query shape selects ordinary `pattern` execution. This API never
builds or refreshes a projection implicitly.

## Reading graph indexes

The fast count and its watch seed use adjacency keys or a current projection
for edge existence. They decode the vertices they need and skip edge
properties. A damaged edge value could still have a valid key and contribute
to a count even when a full scan would reject the value. Run `db.verify()?`
or [scrub the store](SCRUB.md) to check data integrity. Use
`pattern_until` for the general scan and its per-input cancellation points.

## Work and memory limits

The primary plan reports the following `QueryStats` values.

- `examined` charges one unit against `max_examined` per vertex lookup,
  adjacency entry read, point probe or projected target read. Misses,
  mismatched kinds and sampled entries count. The revision check is
  metadata outside that graph work count.
- `matched` is the exact number of qualifying trails. `returned` is one.
- `plan` is `Primary` for both direct and compatible projected counts.
  The general scalar scan reports `Scan`.

A scalar result needs at least one buffered row and 32 bytes. While
processing direct adjacency the executor samples up to 65 IDs per arm.
When both samples fill, subsequent pages hold up to 256 IDs per arm.
The combined limit is the smaller of `max_buffered_rows` and `max_bytes / 8`. One slot
suffices by probing the second arm after each first-arm ID. Each page is
released before constructing the result. The logical payload excludes
allocator slack, cursor keys, one decoded vertex and a caller-owned
projection. Insufficient work or payload allowance returns `Error.TooLarge`
without a partial count.

A tiny first list uses point probes. For longer lists the executor merges
two sorted prefixes. When only one arm fits the sample, it probes any
remaining IDs from that short arm directly in the long arm. When both fill
their pages it resumes the ordered merge, releasing consumed pages. Narrow
page budgets and skew can change how much work a particular pair takes.

[Tests](../graph/pair_tests.blood) compare each direction with direct
enumeration of stored edge pairs, a row query and the general scalar scan.
They cover loops, sparse IDs up to the maximum unsigned 64-bit value,
skewed degrees, tight limits and projection freshness.

## Listing shared neighbors

On main, the same endpoint intersection can answer a row query directly.

```cypher
MATCH (a:Project)-[:Uses]->(h:Tech)<-[:Uses]-(b:Project)
WHERE a.id=$a AND b.id=$b RETURN h.id AS shared
```

This applies to two fixed one-hop segments, one projected middle vertex
ID, two bound outer IDs, kind checks and unnamed edges. Both labels and
directions may differ. The result preserves DFS middle-ID order. For this
shape each eligible middle ID has exactly one trail. Other row shapes,
additional predicates, named edges, sorting, limits and `pattern_until`
keep the regular matcher. See [graph patterns](pattern.md) for its
cumulative expansion charges.

The faster path requires at least one buffered row, 8,192 bytes and
`2 + 4n` examinations, where `n = min(max_buffered_rows, max_bytes/16)`
with integer division. These are selection criteria. Smaller budgets may
still succeed on DFS. The regular matcher stages the entire first
neighborhood, charging at least 16 bytes per child. A successful request
therefore has at most `n` first-hop keys. We reserve two endpoint reads
plus at most `n` keys per arm, `n` probes and `n` middle kind checks.
The right scan switches to ordered probes of the remaining left IDs when
a refill would exceed its allowance. Page and result row limits apply
separately. Two pages require at most 4,096 bytes together, and each
result needs 32 bytes. DFS charges at least 104 expansion bytes for each
complete match, so an admitted request that fit DFS still fits.

The Blood result exposes `observation.operator == .PairRows`.
`distinct_keys` and `witnesses` both equal the number of eligible middle
IDs. `peak_bytes` includes the maximum simultaneous logical payload of
the adjacency pages and output cells. `examined` is the actual work in
`stats.examined`. A regular row query reports `.General` and a fallback
reason for shape, ordering, limits, budget or cancellation support.
