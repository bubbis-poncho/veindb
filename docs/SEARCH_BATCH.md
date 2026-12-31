# Exact vector batches

Use `db.search_batch` when you already have several queries for one current
index. The call runs immediately, synchronously, in the embedded database.
A batch with one packed query also enables deferred verification for that
query. Existing single-query policies and defaults stay unchanged.

```blood
let options = vein.SearchOptions {
    kind: "Doc", vector_field: "vec", dimensions: 384, storage: .Packed,
}
let index = db.search_index_bounded(options, vein.QueryBudget {})?
let queries: Vec<vein.SearchQuery> = [
    vein.SearchQuery { vector: first, limit: 5 },
    vein.SearchQuery { vector: second, limit: 10, min_cosine: 0.4, strict_cosine: true },
]
let answer = db.search_batch(index, queries, vein.SearchBatchOptions {})?
let first_hits = answer.hits[0]
let second_total = answer.work[1].qualified
```

The example assumes two owned 384-component vectors and an open database.
A call accepts 1–32 queries, each with a finite, nonzero vector of the
configured dimension, a positive limit, an empty text string and `ef = 0`.
Use a current index owned by the database. A different owner or stale
generation raises `Error.Conflict`. Empty or oversized groups, nonzero beam,
invalid limits and unsupported pending settings raise `Error.InvalidLimit`.
Malformed vectors and mixed text searches raise `Error.InvalidRecord`.
Budgets use `Error.TooLarge`. Validation, cancellation or any required read
failure aborts the whole request. No partial result is returned.

## What is exact

Answers follow input order. Each list uses descending binary64 cosine
and smaller ID first for equal scores. The calculation uses the same
scale-first normalization, coordinate order and clamping as exhaustive
`.Exact` on a flat projection. The score and cosine fields agree and the
lexical score is zero. This contract includes binary64 rounding. The
[packed interval argument](PACKED_BOUNDS.md) gives the arithmetic assumptions.

Four independent accumulators share one stored or reconstructed coordinate
at a time. Remaining lanes run in scalar order. Both full-precision
`.Flat` and `.Hnsw` scan all eligible vectors. On `.Packed` and
`.HnswPacked` every returned score comes from a current original record.
No graph walk runs. A full scan skips retired nodes before looking at
their old document slots and visits the recent unlinked tail too.

Consecutive queries with identical optional ID lists share a scan. Lists
are compared in supplied order. Reordered or different filters start a
separate scan, even if they describe the same set. A supplied list
deduplicates IDs before lookup and skips missing IDs and documents without
vectors. An empty list cannot match. A missing list means a full scan.
Queries may have different k, thresholds and strictness in a shared scan.

### How deferred verification works

For one query, each valid packed interval either fails the threshold,
proves qualification, or requires a full score to decide membership.
Keep the k largest lower endpoints among **distinct proven qualifiers**.
Their kth endpoint is a lower bound on the final kth score. An upper
endpoint strictly below that bound or the current kth verified score
cannot win. A tied endpoint survives because the ID can still win.
A proven qualifier that loses still increments the pre-limit total once.
A threshold-straddling interval always requires a full score, including
when its rank is already hopeless.

The pending list stores one entry per unresolved query and node. At
the target, finish the current node, discard newly proven losses in
place, then verify the survivors if more than three quarters of the
target remain. Verification also rechecks the cutoff before each
fetch. Keeping node order lets all surviving lanes use a single decoded
source vector. Each group drains completely before the next starts.

Missing or unusable bounds, including dimensions above 65,536, require
authoritative verification. As with bounded exact, a source skipped
under a valid bound can conceal damage to that record. Use exhaustive
search or a scrub for integrity checking.

## Work and limits

`SearchBatchOptions.budget` is a [query budget](../graph/query.blood).
Limits are shared by all requests in the call. The default allows one
million examinations, 10,000 buffered rows and 64 MiB of logical payload.
The index and the caller's input are separate. A 32-query scan of 50,000
nodes needs at least 1,600,000 examinations, plus packed record gets.

| Result field | Meaning |
|---|---|
| `groups` | Number of contiguous equal-filter runs |
| `examined` | Full node visits including retirements, or supplied IDs including duplicates, per query, plus physical original-record gets |
| `source_reads` | Actual record gets across all runs, including cache hits |
| `work[j].source_reads` | Full source scores needed by packed query j, even when another query shares the get |
| `work[j].bounded`, `work[j].pruned` | Intervals evaluated and full scores avoided |
| `work[j].cosines` | Full scores plus bounded evaluations |
| `work[j].qualified` | All threshold matches before truncation to k |
| `ambiguous[j]` | Valid packed intervals that require a membership check |
| `peak_pending` | Maximum observed live unresolved pairs |
| `peak_rows`, `peak_bytes` | Charged logical reservations, including peak source allowance |
| `pending_limit` | Selected target, or zero when no packed pending space is needed |

For packed lanes, `source_reads + pruned` counts all eligible vectors in
that lane. Across an entire call the physical get count can be much lower
than the sum of those per-lane source counts. Identical IDs can be read
again in another filter group. Counts do not measure disk or DRAM traffic.

Set `SearchBatchOptions.pending_limit` to 512 or 2,048 to select a target.
Zero selects 2,048 when the sum of the possible per-query top-k counts
reaches 256 and the larger pending reservation fits. Otherwise it selects
512. A lower target can cause earlier verification and more gets. A
larger target can consume space without improving pruning. Selection
takes place before encountering any source record. A required record
can still exceed the remaining bytes and fail the whole call. If the
automatic choice was 2,048 and the byte limit is tight, an explicit 512
target can leave more space for the source. It may also cause more reads.

The [reservation code](../graph/search_batch.blood) checks products and
sums before allocating query state. Let d be the configured dimension,
B the query count and h the smaller of k, node count and supplied ID
count where present. Reservations include the following.

- Each lane costs one row, 384 bytes of state and output descriptors
  and 8d bytes of normalized coordinates. Reserve h result rows of 32
  bytes and, for bounded packed search, h lower endpoints of 8 bytes.
- Reserve one row of 8 bytes per ID in the longest filter, counting
  duplicates. Only one deduplication set is live at a time.
- For packed candidates, reserve up to target + B − 1 pending rows of
  32 bytes, capped at the total possible pairs. Source decoding reserves
  five more rows, 192 bytes of descriptors and 16d bytes for parsed and
  normalized coordinates. The largest original record fetched adds
  twelve times its encoded length as an allowance for field extraction
  and JSON expansion. This check occurs after storage supplies the
  original buffer and before decoding that record.
- These logical limits exclude allocator slack, hash bucket overhead,
  parser temporaries, storage internals and process runtime. Reserving
  for possible hits can reject a request that would have few winners.

## Cache and cancellation

Use `db.cached_search_batch(mut cache, queries, options)` to prepare or
refresh a declared [search cache](../graph/search_cache.blood) once per
call. Its retention policy also applies when search fails. The cache's
index budget remains separate from the batch scratch budget.

The `search_batch_until` and `cached_search_batch_until` variants take a
final `(QueryStats) -> bool` callback. Returning true raises
`QueryCancelled { stats }`. Polls occur before normalizing each lane,
at each physical node or input ID, before each required get and before
returning. Progress uses `.Scan` and the cumulative examination count,
which can jump by the width of a group. No rows are published while
the call is in progress. The cache variant also polls before preparing
the index. Cache preparation, an individual vector calculation and an
individual record read or decode run to completion.
