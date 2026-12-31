# Directed graph patterns

Use the typed Pattern API or prepare one Cypher-style MATCH. The first node's predicates compile into an ordinary [Query](query.md). Expansion reads forward or reverse adjacency keys directly. For row projections, every qualifying trail produces a row. This differs from a breadth-first walk, which visits an endpoint once at minimum depth.

```blood
let stmt = vein.Pattern.prepare(r#"MATCH p = (a:Person)-[:Knows*1..3]->(b:Person) WHERE a.name = $person RETURN b.name, length(p) AS depth ORDER BY depth LIMIT 20"#)?
let bound = stmt.bind([.Text("Ada")])?
let result = db.pattern(bound, vein.QueryBudget {})?
```

A one-hop relationship variable exposes edge properties.

```cypher
MATCH (a:Person)<-[r:Knows]-(b:Person)
WHERE a.id = $key AND r.since >= 2020
RETURN b.id, r.src, r.dst, r.since
```

## Chained relationships

A chain can combine variable-length steps with single edges, change labels, and turn around at named vertices.

```cypher
MATCH p = (a:Person)-[:Knows*0..2]->(b:Person)-[r:Works]->(o:Org)<-[s:Works]-(c:Person)
WHERE a.name = $person AND o.name = $org AND r.since <= $year AND s.since >= $year
RETURN b.name, o.name, c.name, length(p) AS depth
ORDER BY depth LIMIT 20
```

This finds colleagues of the starting person or of someone they know within two hops. The organization and first employment edge must qualify before the reverse lookup starts. The second employment edge must be different from the first. Edge identity includes stored source, label and destination, independent of traversal direction. A second label on the same pair represents a distinct edge.

For the typed API, `Pattern` describes the first segment. Append a `PatternSegment` to `continuation` for each additional directed segment, with the previous endpoint as its start. `Database.read` accepts the same chain grammar and positional binding order as `Pattern.prepare` with `bind`.

## Current scope

- Every named vertex requires a kind label. All aliases must differ. Internal vertices in a variable-length segment may have any kind.
- Each directed segment uses one label. No star means exactly one edge. A star requires a finite upper bound through `*n`, `*m..n` or `*..n`. The latter defaults to a minimum of one. A zero-hop segment binds its endpoint to the previous vertex. Edge aliases are available on single relationships without a star.
- The full chain may have up to 64 segments and the sum of their upper bounds may be at most 64 hops. An endpoint condition on a variable-length segment can fail at one depth and still succeed at a deeper endpoint.
- An optional path alias supplies `length(path)`, the total hop count across all segments. Each trail can repeat vertices but never a directed relationship. Multiple trails to the same target produce multiple rows. SQL and graph predicates share scalar comparison rules.
- Use qualified endpoint fields such as a.name, a.props.name and b.age. Edge variables have src, dst, label and props metadata, with other names taken from edge properties. Incoming pattern direction preserves the stored source and destination.
- WHERE accepts AND-connected comparisons against scalar literals or named parameters. Bind a map with bind_named or supply values to bind in first-use order. Repeated names share one parameter. Use Blood raw string literals to preserve dollar signs.
- RETURN accepts qualified fields and length(path), optionally aliased with AS. ORDER BY references a projected field or alias. LIMIT takes an unsigned integer. Multiple independent MATCH clauses, optional matches, undirected patterns and updates are outside this subset.

## Counting two-hop trails

For two fixed one-hop segments, [RETURN COUNT(*)](TRAIL_COUNTS.md)
computes an unsigned total without building trail rows. With only two
[bound outer IDs](PAIR.md), `pattern` and `read` intersect the two
neighborhoods directly. Use `pattern_projected` to reuse a compatible
projection. Other count shapes and `pattern_until` charge source scans
and summary state. Use `watch_trails` for updates.

## Budgets

The root query uses normal query limits. Expansion traverses depth-first and charges each scanned relationship against the remaining examined-record count. Source lookups and edge property hydration are additional reads. Projected cells and cumulative path ID and segment offset bytes share an expansion byte budget. The maximum buffered row count also caps pending paths. ORDER BY sorts buffered matches before LIMIT. Each adjacency list must fit the configured expansion budget, including when a small LIMIT might need only one result. Excessive fan-out, work or payload fails the statement instead of returning a partial graph.


## Cooperative cancellation

```blood
let result = db.pattern_until(bound, vein.QueryBudget {}, { stats =>
    stats.examined >= 10000
})?
```

Returning true raises `QueryCancelled` with cumulative progress, without returning partial rows. The callback runs during root selection, adjacency scans, trail processing and sorting. The examined count includes root records and scanned relationships, including those rejected for reuse. The matched count records complete qualifying trails before LIMIT. A cancelled statement can be run again with the same bound pattern.
