# Four-hop bridge rows

A file index can record one `Touches` link from each file to each commit
that changed it. Find files that changed alongside the first file in one
commit and alongside the second file in a different commit.

```blood
let query = vein.Pattern.prepare(r#"MATCH (a:File)-[:Touches]->(l:Commit)<-[:Touches]-(x:File)-[:Touches]->(r:Commit)<-[:Touches]-(b:File) WHERE a.id=$a AND b.id=$b RETURN x.id AS shared"#)?
let bound = query.bind([.UInt(7), .UInt(19)])?
let answer = db.pattern_adaptive(bound, vein.QueryBudget {})?
```

In Blood, `pattern_adaptive` opts into this execution plan through the
Blood API. The ordinary [pattern executor](pattern.md) remains available
through `db.pattern` and `db.read`. Use the separate
[shared-neighbor operator](PAIR.md) for two hops.

## Which queries qualify

The plan needs exactly four one-hop segments with a single relationship
label and alternating directions. Either starting direction works. All
three outer and middle file positions have the same kind. The two
intermediate commits share a second, different kind. Kinds, aliases and
the relationship label are chosen by the caller. Only the two endpoint
IDs may be filtered, with one equality each to an unsigned integer or a
nonnegative signed integer. The output must be the single middle vertex
ID, optionally renamed. Edge aliases, additional predicates, variable
hop counts, sorting and limits use the general executor.

Each valid trail produces one row. The sequence follows the first
endpoint's adjacency, then ascending bridge IDs for each left commit,
then ascending right commits per bridge. A bridge file can occur many
times. The endpoint IDs may coincide. Using either endpoint as the
bridge would traverse a stored link twice. Likewise, using one commit
on both sides would reuse the bridge file's link. These choices are
excluded. For a bridge file with qualifying commit sets L and R, its
row count is `|L| × |R| − |L ∩ R|`. For example, L = {11,12} and
R = {11,13} give three rows because the choice (11,11) is illegal.

## Selection and observations

The executor reads the first endpoint's commits, skips wrong commit
kinds, stores each qualifying left path in order and groups by candidate
bridge ID. It chooses the second traversal before emitting any row.

| `result.observation.operator` | Execution |
|---|---|
| `BridgeEmpty` | No left candidates or an absent or mistyped endpoint. Skip the second traversal. |
| `BridgeProbe` | For distinct endpoints and one through eight candidate IDs, probe the corresponding edge key for each qualifying right commit. |
| `BridgeIndex` | For equal endpoints, build the ordered right index directly from the left witnesses. For distinct endpoints with more than eight candidates, scan the members of each qualifying right commit and retain only the intersection with the candidate map. |
| `General` | Use the general matcher. `fallback` identifies an unsupported shape, ordering or limit, or a budget below the initial one-row, 32-byte minimum. |

The threshold of eight is a heuristic. All three strategies keep
the same ordered witnesses. Each surviving candidate's kind is checked
once before replay. `distinct_keys` counts candidate IDs before that
check and `witnesses` counts all retained left and right entries,
including candidates later excluded by kind. `stats.matched` and
`stats.returned` count successful trails. As with the two-hop plan, an
edge key suffices for existence. Reads may skip payloads and unrelated
records. Use [scrubbing](SCRUB.md) to check data integrity.

## Limits and cancellation

Every scanned adjacency key, vertex lookup and point probe consumes one
unit of `max_examined`, including misses. `observation.examined` is the
actual `stats.examined` for the chosen plan. Access to an empty prefix
can involve a storage seek with zero scanned keys. A query may read
more keys than depth-first evaluation on skewed data.

`max_bytes` and `max_buffered_rows` cover the combined live payload.
Each item in this table also costs one buffered row. The peak simultaneous
charge is reported in `observation.peak_bytes`.

| Item | Logical bytes |
|---|---:|
| One ID in a live adjacency page | 8 |
| One bridge group including key, map slot, ID, vector descriptor and status | 56 |
| One left commit and bridge slot | 16 |
| One retained right commit | 8 |
| One output cell | 32 |

The inner and outer pages coexist during expansion. Each holds up to
256 IDs and shrinks to the remaining allowance. Ordered scans resume
strictly after the previous key. When the remaining allowance is zero,
a further key fails the query. A completed page's logical charge is
released before its next refill. The accounting excludes the statement,
cursor keys, map overhead, allocator capacity, decoded records and
storage buffers. The plan can need more simultaneous state than DFS.

```blood
let answer = db.pattern_adaptive_until(bound, vein.QueryBudget {}, { progress =>
    progress.examined >= 10000 || progress.matched >= 1000
})?
```

Callbacks can stop execution before work, on scanned inputs, vertex
reads, point probes and during ordered replay. Cancellation raises
`QueryCancelled` with accumulated progress. Budget exhaustion raises
`Error.TooLarge`. Neither failure publishes partial rows. No plan retry
occurs after the first input. This query reads the current handle's
graph. Each invocation rebuilds its private state, with no background
index or subscription.
